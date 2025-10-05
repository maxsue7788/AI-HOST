# 系统监控模块
"""
MultimodalMind 系统监控

提供系统性能监控、健康检查和指标收集功能：
- CPU/内存/磁盘/GPU使用情况
- 响应时间和吞吐量监控
- 健康检查和告警
- 性能基准测试
"""

import time
import platform
import psutil
import threading
from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import statistics
import json


@dataclass
class MetricPoint:
    """指标数据点"""
    timestamp: float
    value: float
    tags: Dict[str, str] = field(default_factory=dict)


@dataclass
class MetricSeries:
    """指标序列"""
    name: str
    points: List[MetricPoint] = field(default_factory=list)
    unit: str = ""
    description: str = ""


class MetricsCollector:
    """指标收集器"""

    def __init__(self):
        self._metrics: Dict[str, MetricSeries] = {}
        self._lock = threading.RLock()

    def add_metric(self, name: str, value: float, tags: Optional[Dict[str, str]] = None,
                   unit: str = "", description: str = ""):
        """
        添加指标数据点

        Args:
            name: 指标名称
            value: 指标值
            tags: 标签
            unit: 单位
            description: 描述
        """
        tags = tags or {}
        timestamp = time.time()

        with self._lock:
            if name not in self._metrics:
                self._metrics[name] = MetricSeries(name=name, unit=unit, description=description)

            metric = self._metrics[name]
            point = MetricPoint(timestamp=timestamp, value=value, tags=tags)
            metric.points.append(point)

            # 限制数据点数量，避免内存溢出
            if len(metric.points) > 10000:
                metric.points = metric.points[-5000:]

    def get_metric(self, name: str, time_range: Optional[timedelta] = None) -> Optional[MetricSeries]:
        """
        获取指标数据

        Args:
            name: 指标名称
            time_range: 时间范围

        Returns:
            指标序列
        """
        with self._lock:
            if name not in self._metrics:
                return None

            metric = self._metrics[name]
            if time_range is None:
                return metric

            # 过滤时间范围内的数据点
            cutoff_time = time.time() - time_range.total_seconds()
            filtered_points = [p for p in metric.points if p.timestamp >= cutoff_time]

            return MetricSeries(
                name=metric.name,
                points=filtered_points,
                unit=metric.unit,
                description=metric.description
            )

    def get_all_metrics(self) -> Dict[str, MetricSeries]:
        """获取所有指标"""
        with self._lock:
            return self._metrics.copy()

    def clear_metric(self, name: str):
        """清除指标数据"""
        with self._lock:
            if name in self._metrics:
                self._metrics[name].points.clear()

    def get_metric_stats(self, name: str, time_range: Optional[timedelta] = None) -> Optional[Dict[str, float]]:
        """
        获取指标统计信息

        Args:
            name: 指标名称
            time_range: 时间范围

        Returns:
            统计信息字典
        """
        metric = self.get_metric(name, time_range)
        if not metric or not metric.points:
            return None

        values = [p.value for p in metric.points]

        try:
            return {
                "count": len(values),
                "min": min(values),
                "max": max(values),
                "mean": statistics.mean(values),
                "median": statistics.median(values),
                "stdev": statistics.stdev(values) if len(values) > 1 else 0,
                "latest": values[-1],
                "unit": metric.unit
            }
        except statistics.StatisticsError:
            return {
                "count": len(values),
                "latest": values[-1],
                "unit": metric.unit
            }


class HealthChecker:
    """健康检查器"""

    def __init__(self):
        self._checks: Dict[str, Callable[[], Dict[str, Any]]] = {}

    def add_check(self, name: str, check_func: Callable[[], Dict[str, Any]]):
        """
        添加健康检查

        Args:
            name: 检查名称
            check_func: 检查函数，返回检查结果字典
        """
        self._checks[name] = check_func

    def run_check(self, name: str) -> Optional[Dict[str, Any]]:
        """
        运行单个健康检查

        Args:
            name: 检查名称

        Returns:
            检查结果
        """
        if name not in self._checks:
            return None

        try:
            result = self._checks[name]()
            result["timestamp"] = datetime.now().isoformat()
            return result
        except Exception as e:
            return {
                "status": "error",
                "message": f"Check failed: {str(e)}",
                "timestamp": datetime.now().isoformat()
            }

    def run_all_checks(self) -> Dict[str, Dict[str, Any]]:
        """
        运行所有健康检查

        Returns:
            所有检查结果
        """
        results = {}
        for name in self._checks:
            results[name] = self.run_check(name)
        return results

    def is_healthy(self, results: Optional[Dict[str, Dict[str, Any]]] = None) -> bool:
        """
        检查系统是否健康

        Args:
            results: 检查结果，如果为None则运行所有检查

        Returns:
            是否健康
        """
        if results is None:
            results = self.run_all_checks()

        for result in results.values():
            if result.get("status") != "healthy":
                return False

        return True


class SystemMonitor:
    """系统监控主类"""

    def __init__(self, config: Optional[Dict[str, Any]] = None):
        """
        初始化系统监控器

        Args:
            config: 配置字典
        """
        self.config = config or {}
        self.metrics = MetricsCollector()
        self.health_checker = HealthChecker()
        self._monitoring = False
        self._monitor_thread: Optional[threading.Thread] = None
        self._lock = threading.RLock()

        # 初始化默认健康检查
        self._init_default_checks()

        # 初始化默认指标收集
        self._init_default_metrics()

    def _init_default_checks(self):
        """初始化默认健康检查"""

        # CPU使用率检查
        def cpu_check():
            cpu_percent = psutil.cpu_percent(interval=1)
            threshold = self.config.get("cpu_threshold", 90)
            return {
                "status": "healthy" if cpu_percent < threshold else "warning",
                "message": f"CPU usage: {cpu_percent}%",
                "value": cpu_percent,
                "threshold": threshold
            }

        # 内存使用率检查
        def memory_check():
            memory = psutil.virtual_memory()
            threshold = self.config.get("memory_threshold", 85)
            return {
                "status": "healthy" if memory.percent < threshold else "warning",
                "message": f"Memory usage: {memory.percent}%",
                "value": memory.percent,
                "threshold": threshold,
                "available": memory.available,
                "total": memory.total
            }

        # 磁盘使用率检查
        def disk_check():
            disk = psutil.disk_usage('/')
            threshold = self.config.get("disk_threshold", 90)
            return {
                "status": "healthy" if disk.percent < threshold else "warning",
                "message": f"Disk usage: {disk.percent}%",
                "value": disk.percent,
                "threshold": threshold,
                "free": disk.free,
                "total": disk.total
            }

        self.health_checker.add_check("cpu", cpu_check)
        self.health_checker.add_check("memory", memory_check)
        self.health_checker.add_check("disk", disk_check)

    def _init_default_metrics(self):
        """初始化默认指标收集"""

        # 系统指标
        self.metrics.add_metric("cpu_percent", 0.0, unit="%", description="CPU使用率")
        self.metrics.add_metric("memory_percent", 0.0, unit="%", description="内存使用率")
        self.metrics.add_metric("disk_percent", 0.0, unit="%", description="磁盘使用率")

        # 网络指标
        self.metrics.add_metric("network_bytes_sent", 0.0, unit="bytes", description="网络发送字节数")
        self.metrics.add_metric("network_bytes_recv", 0.0, unit="bytes", description="网络接收字节数")

        # 进程指标
        self.metrics.add_metric("process_count", 0.0, unit="count", description="进程数量")

    def start_monitoring(self, interval: float = 60.0):
        """
        开始监控

        Args:
            interval: 监控间隔(秒)
        """
        with self._lock:
            if self._monitoring:
                return

            self._monitoring = True
            self._monitor_thread = threading.Thread(
                target=self._monitor_loop,
                args=(interval,),
                daemon=True
            )
            self._monitor_thread.start()

    def stop_monitoring(self):
        """停止监控"""
        with self._lock:
            self._monitoring = False
            if self._monitor_thread:
                self._monitor_thread.join(timeout=5)

    def _monitor_loop(self, interval: float):
        """监控循环"""
        while self._monitoring:
            try:
                self._collect_system_metrics()
                time.sleep(interval)
            except Exception as e:
                print(f"Monitoring error: {e}")
                time.sleep(interval)

    def _collect_system_metrics(self):
        """收集系统指标"""

        # CPU信息
        cpu_percent = psutil.cpu_percent()
        self.metrics.add_metric("cpu_percent", cpu_percent)

        # 内存信息
        memory = psutil.virtual_memory()
        self.metrics.add_metric("memory_percent", memory.percent)

        # 磁盘信息
        disk = psutil.disk_usage('/')
        self.metrics.add_metric("disk_percent", disk.percent)

        # 网络信息
        net = psutil.net_io_counters()
        self.metrics.add_metric("network_bytes_sent", net.bytes_sent)
        self.metrics.add_metric("network_bytes_recv", net.bytes_recv)

        # 进程数量
        process_count = len(psutil.pids())
        self.metrics.add_metric("process_count", process_count)

    def track_performance(self, operation: str):
        """
        性能跟踪装饰器

        Args:
            operation: 操作名称

        Returns:
            装饰器函数
        """
        def decorator(func):
            def wrapper(*args, **kwargs):
                start_time = time.time()
                try:
                    result = func(*args, **kwargs)
                    duration = time.time() - start_time

                    # 记录性能指标
                    self.metrics.add_metric(
                        f"operation_duration_{operation}",
                        duration * 1000,  # 转换为毫秒
                        unit="ms",
                        description=f"Operation {operation} duration"
                    )

                    return result
                except Exception as e:
                    duration = time.time() - start_time

                    # 记录失败操作
                    self.metrics.add_metric(
                        f"operation_failed_{operation}",
                        1.0,
                        unit="count",
                        description=f"Operation {operation} failure count"
                    )

                    raise e

            return wrapper
        return decorator

    def get_system_info(self) -> Dict[str, Any]:
        """获取系统信息"""
        return {
            "cpu_count": psutil.cpu_count(),
            "cpu_count_logical": psutil.cpu_count(logical=True),
            "memory_total": psutil.virtual_memory().total,
            "disk_total": psutil.disk_usage('/').total,
            "platform": platform.platform(),
            "python_version": platform.python_version()
        }

    def get_health_status(self) -> Dict[str, Any]:
        """获取健康状态"""
        health_results = self.health_checker.run_all_checks()
        return {
            "overall_healthy": self.health_checker.is_healthy(health_results),
            "checks": health_results,
            "timestamp": datetime.now().isoformat()
        }

    def get_performance_report(self, time_range: Optional[timedelta] = None) -> Dict[str, Any]:
        """
        获取性能报告

        Args:
            time_range: 时间范围

        Returns:
            性能报告字典
        """
        report = {
            "time_range": str(time_range) if time_range else "all",
            "timestamp": datetime.now().isoformat(),
            "metrics": {}
        }

        # 获取关键指标的统计信息
        key_metrics = [
            "cpu_percent",
            "memory_percent",
            "disk_percent",
            "network_bytes_sent",
            "network_bytes_recv"
        ]

        for metric_name in key_metrics:
            stats = self.metrics.get_metric_stats(metric_name, time_range)
            if stats:
                report["metrics"][metric_name] = stats

        return report

    def export_metrics(self, format: str = "json") -> str:
        """
        导出指标数据

        Args:
            format: 导出格式 (json/csv)

        Returns:
            导出的字符串
        """
        if format == "json":
            metrics_data = {}
            for name, series in self.metrics.get_all_metrics().items():
                metrics_data[name] = {
                    "unit": series.unit,
                    "description": series.description,
                    "points": [
                        {
                            "timestamp": p.timestamp,
                            "value": p.value,
                            "tags": p.tags
                        }
                        for p in series.points
                    ]
                }
            return json.dumps(metrics_data, indent=2, default=str)

        elif format == "csv":
            lines = ["name,timestamp,value,unit,tags"]
            for name, series in self.metrics.get_all_metrics().items():
                for point in series.points:
                    tags_str = json.dumps(point.tags)
                    lines.append(f"{name},{point.timestamp},{point.value},{series.unit},{tags_str}")
            return "\n".join(lines)

        else:
            raise ValueError(f"Unsupported export format: {format}")


# 全局监控器实例
_monitor_instance = None
_monitor_lock = threading.Lock()


def get_system_monitor(config: Optional[Dict[str, Any]] = None) -> SystemMonitor:
    """
    获取全局系统监控器实例

    Args:
        config: 配置字典

    Returns:
        SystemMonitor实例
    """
    global _monitor_instance

    if _monitor_instance is None:
        with _monitor_lock:
            if _monitor_instance is None:
                _monitor_instance = SystemMonitor(config)

    return _monitor_instance
