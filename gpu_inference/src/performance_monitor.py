# 性能监控器
"""
MultimodalMind GPU推理性能监控

提供详细的性能监控和分析功能：
- 推理延迟和吞吐量监控
- GPU资源使用情况
- 内存和显存使用统计
- 性能瓶颈分析
- 实时监控和告警
"""

import time
import threading
import psutil
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import logging
import torch


@dataclass
class PerformanceMetrics:
    """性能指标"""
    timestamp: float = field(default_factory=time.time)
    inference_count: int = 0
    total_inference_time: float = 0.0
    average_latency: float = 0.0
    throughput: float = 0.0  # requests per second
    p50_latency: float = 0.0
    p95_latency: float = 0.0
    p99_latency: float = 0.0
    min_latency: float = 0.0
    max_latency: float = 0.0

    # GPU指标
    gpu_memory_used: float = 0.0  # MB
    gpu_memory_total: float = 0.0  # MB
    gpu_utilization: float = 0.0   # %

    # CPU指标
    cpu_usage: float = 0.0         # %
    memory_used: float = 0.0       # MB
    memory_total: float = 0.0      # MB

    # 系统指标
    active_threads: int = 0
    queue_size: int = 0


class PerformanceMonitor:
    """性能监控器"""

    def __init__(self, device: torch.device = None,
                 collection_interval: float = 1.0,
                 retention_period: int = 3600):  # 1小时
        """
        初始化性能监控器

        Args:
            device: 计算设备
            collection_interval: 收集间隔(秒)
            retention_period: 数据保留周期(秒)
        """
        self.device = device or torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.collection_interval = collection_interval
        self.retention_period = retention_period

        self.logger = logging.getLogger("performance_monitor")

        # 数据存储
        self.metrics_history: List[PerformanceMetrics] = []
        self.inference_latencies: List[float] = []

        # 同步锁
        self.lock = threading.RLock()
        self.monitoring = False
        self.monitor_thread: Optional[threading.Thread] = None

        # 告警配置
        self.alerts: Dict[str, Dict[str, Any]] = {}
        self.alert_callbacks: List[Callable] = []

        # 统计信息
        self.total_requests = 0
        self.error_count = 0

    def start_monitoring(self):
        """开始监控"""
        with self.lock:
            if self.monitoring:
                return

            self.monitoring = True
            self.monitor_thread = threading.Thread(
                target=self._monitoring_loop,
                daemon=True,
                name="performance-monitor"
            )
            self.monitor_thread.start()

            self.logger.info("Performance monitoring started")

    def stop_monitoring(self):
        """停止监控"""
        with self.lock:
            if not self.monitoring:
                return

            self.monitoring = False
            if self.monitor_thread:
                self.monitor_thread.join(timeout=5)

            self.logger.info("Performance monitoring stopped")

    def record_inference(self, latency: float, success: bool = True):
        """
        记录推理性能

        Args:
            latency: 推理延迟(秒)
            success: 是否成功
        """
        with self.lock:
            self.total_requests += 1
            if not success:
                self.error_count += 1

            # 记录延迟
            self.inference_latencies.append(latency)

            # 限制延迟历史长度
            if len(self.inference_latencies) > 10000:
                self.inference_latencies = self.inference_latencies[-5000:]

    def _monitoring_loop(self):
        """监控循环"""
        while self.monitoring:
            try:
                metrics = self._collect_metrics()
                self._store_metrics(metrics)
                self._check_alerts(metrics)

                time.sleep(self.collection_interval)
            except Exception as e:
                self.logger.error(f"Error in monitoring loop: {e}")
                time.sleep(self.collection_interval)

    def _collect_metrics(self) -> PerformanceMetrics:
        """收集性能指标"""
        metrics = PerformanceMetrics()

        # 推理性能统计
        if self.inference_latencies:
            metrics.inference_count = len(self.inference_latencies)
            metrics.total_inference_time = sum(self.inference_latencies)
            metrics.average_latency = metrics.total_inference_time / metrics.inference_count

            # 计算百分位数
            sorted_latencies = sorted(self.inference_latencies)
            n = len(sorted_latencies)

            metrics.min_latency = sorted_latencies[0]
            metrics.max_latency = sorted_latencies[-1]
            metrics.p50_latency = sorted_latencies[int(n * 0.5)]
            metrics.p95_latency = sorted_latencies[int(n * 0.95)]
            metrics.p99_latency = sorted_latencies[int(n * 0.99)]

            # 计算吞吐量 (requests per second)
            if metrics.average_latency > 0:
                metrics.throughput = 1.0 / metrics.average_latency

        # GPU指标
        if self.device.type == "cuda" and torch.cuda.is_available():
            try:
                gpu_id = self.device.index or 0
                gpu_memory = torch.cuda.mem_get_info(gpu_id)
                metrics.gpu_memory_used = (gpu_memory[1] - gpu_memory[0]) / 1024 / 1024  # MB
                metrics.gpu_memory_total = gpu_memory[1] / 1024 / 1024  # MB

                # GPU利用率 (这里是简化的实现，实际需要更精确的方法)
                metrics.gpu_utilization = 0.0  # 占位符
            except Exception as e:
                self.logger.debug(f"Failed to collect GPU metrics: {e}")

        # CPU和内存指标
        try:
            metrics.cpu_usage = psutil.cpu_percent(interval=None)
            memory = psutil.virtual_memory()
            metrics.memory_used = memory.used / 1024 / 1024  # MB
            metrics.memory_total = memory.total / 1024 / 1024  # MB
        except Exception as e:
            self.logger.debug(f"Failed to collect system metrics: {e}")

        # 系统指标
        try:
            metrics.active_threads = threading.active_count()
            # 队列大小需要从推理引擎获取，这里暂时设为0
            metrics.queue_size = 0
        except Exception as e:
            self.logger.debug(f"Failed to collect thread metrics: {e}")

        return metrics

    def _store_metrics(self, metrics: PerformanceMetrics):
        """存储指标数据"""
        with self.lock:
            self.metrics_history.append(metrics)

            # 清理过期数据
            cutoff_time = time.time() - self.retention_period
            self.metrics_history = [
                m for m in self.metrics_history
                if m.timestamp > cutoff_time
            ]

    def _check_alerts(self, metrics: PerformanceMetrics):
        """检查告警条件"""
        for alert_name, alert_config in self.alerts.items():
            try:
                metric_name = alert_config["metric"]
                operator = alert_config["operator"]
                threshold = alert_config["threshold"]
                window = alert_config.get("window", 60)  # 默认60秒窗口

                # 获取指标历史值
                metric_values = self._get_metric_history(metric_name, window)

                if not metric_values:
                    continue

                current_value = getattr(metrics, metric_name, 0)

                # 检查是否触发告警
                if self._check_threshold(current_value, operator, threshold):
                    alert_info = {
                        "alert_name": alert_name,
                        "metric": metric_name,
                        "value": current_value,
                        "threshold": threshold,
                        "operator": operator,
                        "timestamp": metrics.timestamp
                    }

                    # 调用告警回调
                    for callback in self.alert_callbacks:
                        try:
                            callback(alert_info)
                        except Exception as e:
                            self.logger.error(f"Alert callback failed: {e}")

            except Exception as e:
                self.logger.error(f"Error checking alert {alert_name}: {e}")

    def _get_metric_history(self, metric_name: str, window: float) -> List[float]:
        """获取指标历史值"""
        cutoff_time = time.time() - window
        values = []

        with self.lock:
            for metrics in self.metrics_history:
                if metrics.timestamp > cutoff_time:
                    value = getattr(metrics, metric_name, None)
                    if value is not None:
                        values.append(value)

        return values

    def _check_threshold(self, value: float, operator: str, threshold: float) -> bool:
        """检查阈值条件"""
        if operator == ">":
            return value > threshold
        elif operator == ">=":
            return value >= threshold
        elif operator == "<":
            return value < threshold
        elif operator == "<=":
            return value <= threshold
        elif operator == "==":
            return abs(value - threshold) < 1e-6
        elif operator == "!=":
            return abs(value - threshold) >= 1e-6
        else:
            self.logger.warning(f"Unknown operator: {operator}")
            return False

    def add_alert(self, name: str, metric: str, operator: str,
                  threshold: float, window: float = 60):
        """
        添加告警

        Args:
            name: 告警名称
            metric: 指标名称
            operator: 操作符 (>, >=, <, <=, ==, !=)
            threshold: 阈值
            window: 检查窗口(秒)
        """
        self.alerts[name] = {
            "metric": metric,
            "operator": operator,
            "threshold": threshold,
            "window": window
        }
        self.logger.info(f"Alert added: {name}")

    def remove_alert(self, name: str):
        """
        移除告警

        Args:
            name: 告警名称
        """
        if name in self.alerts:
            del self.alerts[name]
            self.logger.info(f"Alert removed: {name}")

    def add_alert_callback(self, callback: Callable):
        """
        添加告警回调

        Args:
            callback: 回调函数
        """
        self.alert_callbacks.append(callback)

    def get_current_metrics(self) -> PerformanceMetrics:
        """
        获取当前指标

        Returns:
            当前性能指标
        """
        return self._collect_metrics()

    def get_metrics_history(self, time_range: Optional[timedelta] = None) -> List[PerformanceMetrics]:
        """
        获取指标历史

        Args:
            time_range: 时间范围

        Returns:
            指标历史列表
        """
        with self.lock:
            if time_range is None:
                return self.metrics_history.copy()

            cutoff_time = time.time() - time_range.total_seconds()
            return [
                m for m in self.metrics_history
                if m.timestamp > cutoff_time
            ]

    def get_statistics(self, time_range: Optional[timedelta] = None) -> Dict[str, Any]:
        """
        获取统计信息

        Args:
            time_range: 时间范围

        Returns:
            统计信息字典
        """
        metrics = self.get_metrics_history(time_range)

        if not metrics:
            return {}

        stats = {
            "total_samples": len(metrics),
            "time_range_start": metrics[0].timestamp if metrics else None,
            "time_range_end": metrics[-1].timestamp if metrics else None,
            "average_throughput": sum(m.throughput for m in metrics) / len(metrics),
            "peak_throughput": max(m.throughput for m in metrics),
            "average_latency": sum(m.average_latency for m in metrics) / len(metrics),
            "peak_latency": max(m.p95_latency for m in metrics),
            "average_cpu_usage": sum(m.cpu_usage for m in metrics) / len(metrics),
            "peak_cpu_usage": max(m.cpu_usage for m in metrics),
            "average_memory_usage": sum(m.memory_used for m in metrics) / len(metrics),
            "total_requests": self.total_requests,
            "error_count": self.error_count,
            "error_rate": self.error_count / self.total_requests if self.total_requests > 0 else 0
        }

        if self.device.type == "cuda":
            stats.update({
                "average_gpu_memory": sum(m.gpu_memory_used for m in metrics) / len(metrics),
                "peak_gpu_memory": max(m.gpu_memory_used for m in metrics),
                "gpu_memory_efficiency": 1.0 - (stats["peak_gpu_memory"] / max(m.gpu_memory_total for m in metrics))
            })

        return stats

    def export_metrics(self, format: str = "json", time_range: Optional[timedelta] = None) -> str:
        """
        导出指标数据

        Args:
            format: 导出格式 ("json", "csv")
            time_range: 时间范围

        Returns:
            导出的字符串数据
        """
        metrics = self.get_metrics_history(time_range)

        if format == "json":
            import json
            return json.dumps([
                {
                    "timestamp": m.timestamp,
                    "inference_count": m.inference_count,
                    "average_latency": m.average_latency,
                    "throughput": m.throughput,
                    "p95_latency": m.p95_latency,
                    "gpu_memory_used": m.gpu_memory_used,
                    "cpu_usage": m.cpu_usage,
                    "memory_used": m.memory_used
                }
                for m in metrics
            ], indent=2)

        elif format == "csv":
            lines = ["timestamp,inference_count,average_latency,throughput,p95_latency,gpu_memory_used,cpu_usage,memory_used"]
            for m in metrics:
                lines.append(",")
            return "\n".join(lines)

        else:
            raise ValueError(f"Unsupported export format: {format}")

    def reset_statistics(self):
        """重置统计信息"""
        with self.lock:
            self.metrics_history.clear()
            self.inference_latencies.clear()
            self.total_requests = 0
            self.error_count = 0

        self.logger.info("Statistics reset")


# 全局性能监控器实例
_monitor_instance = None
_monitor_lock = threading.Lock()


def get_performance_monitor(device: torch.device = None) -> PerformanceMonitor:
    """
    获取全局性能监控器实例

    Args:
        device: 计算设备

    Returns:
        PerformanceMonitor实例
    """
    global _monitor_instance

    if _monitor_instance is None:
        with _monitor_lock:
            if _monitor_instance is None:
                _monitor_instance = PerformanceMonitor(device=device)

    return _monitor_instance



