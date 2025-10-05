# 事件总线系统
"""
MultimodalMind 事件总线系统

提供模块间的松耦合通信机制：
- 事件发布订阅模式
- 异步事件处理
- 事件过滤和路由
- 事件监控和调试
"""

import asyncio
import threading
import time
from typing import Any, Dict, List, Callable, Optional, Union
from dataclasses import dataclass, field
from enum import Enum
import queue
import logging
from concurrent.futures import ThreadPoolExecutor


class EventPriority(Enum):
    """事件优先级"""
    LOW = 0
    NORMAL = 1
    HIGH = 2
    CRITICAL = 3


@dataclass
class Event:
    """事件对象"""
    name: str
    data: Any = None
    source: str = ""
    priority: EventPriority = EventPriority.NORMAL
    timestamp: float = field(default_factory=time.time)
    correlation_id: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "data": self.data,
            "source": self.source,
            "priority": self.priority.value,
            "timestamp": self.timestamp,
            "correlation_id": self.correlation_id,
            "metadata": self.metadata
        }


class EventFilter:
    """事件过滤器"""

    def __init__(self, criteria: Dict[str, Any]):
        """
        初始化过滤器

        Args:
            criteria: 过滤条件
        """
        self.criteria = criteria

    def matches(self, event: Event) -> bool:
        """
        检查事件是否匹配过滤条件

        Args:
            event: 事件对象

        Returns:
            是否匹配
        """
        for key, value in self.criteria.items():
            if key == "name_pattern":
                import re
                if not re.match(value, event.name):
                    return False
            elif key == "source":
                if event.source != value:
                    return False
            elif key == "priority_min":
                if event.priority.value < value:
                    return False
            elif key == "priority_max":
                if event.priority.value > value:
                    return False
            elif key == "data_contains":
                if not self._contains_value(event.data, value):
                    return False
            elif hasattr(event, key):
                if getattr(event, key) != value:
                    return False

        return True

    def _contains_value(self, data: Any, value: Any) -> bool:
        """检查数据是否包含指定值"""
        if isinstance(data, dict):
            return value in data.values() or any(self._contains_value(v, value) for v in data.values())
        elif isinstance(data, (list, tuple)):
            return value in data or any(self._contains_value(item, value) for item in data)
        else:
            return data == value


class EventHandler:
    """事件处理器"""

    def __init__(self, callback: Callable[[Event], Any], filter_criteria: Optional[Dict[str, Any]] = None):
        """
        初始化事件处理器

        Args:
            callback: 回调函数
            filter_criteria: 过滤条件
        """
        self.callback = callback
        self.filter = EventFilter(filter_criteria or {})
        self.call_count = 0
        self.last_called = None
        self.errors = []

    def can_handle(self, event: Event) -> bool:
        """
        检查是否可以处理事件

        Args:
            event: 事件对象

        Returns:
            是否可以处理
        """
        return self.filter.matches(event)

    def handle(self, event: Event) -> Any:
        """
        处理事件

        Args:
            event: 事件对象

        Returns:
            处理结果
        """
        try:
            self.call_count += 1
            self.last_called = time.time()
            return self.callback(event)
        except Exception as e:
            self.errors.append({
                "timestamp": time.time(),
                "event": event.name,
                "error": str(e)
            })
            raise e


class EventBus:
    """事件总线"""

    def __init__(self, async_mode: bool = True, max_queue_size: int = 1000):
        """
        初始化事件总线

        Args:
            async_mode: 是否异步模式
            max_queue_size: 最大队列大小
        """
        self.async_mode = async_mode
        self.handlers: Dict[str, List[EventHandler]] = {}
        self.global_handlers: List[EventHandler] = []
        self.event_queue = queue.Queue(maxsize=max_queue_size)
        self.running = False
        self.worker_thread = None
        self.executor = ThreadPoolExecutor(max_workers=4, thread_name_prefix="event-bus")

        # 统计信息
        self.stats = {
            "events_published": 0,
            "events_processed": 0,
            "events_failed": 0,
            "handlers_called": 0
        }

        # 锁
        self.lock = threading.RLock()

    def start(self):
        """启动事件总线"""
        with self.lock:
            if self.running:
                return

            self.running = True
            if self.async_mode:
                self.worker_thread = threading.Thread(
                    target=self._process_events,
                    daemon=True,
                    name="event-bus-worker"
                )
                self.worker_thread.start()

    def stop(self, timeout: float = 5.0):
        """停止事件总线"""
        with self.lock:
            if not self.running:
                return

            self.running = False
            self.event_queue.put(None)  # 发送停止信号

            if self.worker_thread:
                self.worker_thread.join(timeout=timeout)

            self.executor.shutdown(wait=True)

    def publish(self, event: Union[Event, str], data: Any = None, **kwargs) -> str:
        """
        发布事件

        Args:
            event: 事件对象或事件名称
            data: 事件数据
            **kwargs: 其他事件参数

        Returns:
            事件ID
        """
        if isinstance(event, str):
            event = Event(name=event, data=data, **kwargs)

        event.correlation_id = event.correlation_id or f"evt_{int(time.time() * 1000000)}"

        with self.lock:
            self.stats["events_published"] += 1

        if self.async_mode and self.running:
            try:
                self.event_queue.put(event, timeout=1.0)
            except queue.Full:
                logging.warning("Event queue is full, dropping event")
                with self.lock:
                    self.stats["events_failed"] += 1
                return event.correlation_id
        else:
            self._process_event_sync(event)

        return event.correlation_id

    def subscribe(self, event_pattern: str, callback: Callable[[Event], Any],
                  filter_criteria: Optional[Dict[str, Any]] = None) -> str:
        """
        订阅事件

        Args:
            event_pattern: 事件模式（支持通配符）
            callback: 回调函数
            filter_criteria: 过滤条件

        Returns:
            订阅ID
        """
        handler = EventHandler(callback, filter_criteria)
        subscription_id = f"sub_{id(handler)}"

        with self.lock:
            if event_pattern not in self.handlers:
                self.handlers[event_pattern] = []
            self.handlers[event_pattern].append(handler)

        return subscription_id

    def unsubscribe(self, subscription_id: str) -> bool:
        """
        取消订阅

        Args:
            subscription_id: 订阅ID

        Returns:
            是否成功取消
        """
        # 这里需要更复杂的实现来跟踪订阅ID
        # 暂时返回False表示未实现
        return False

    def on(self, event_pattern: str, filter_criteria: Optional[Dict[str, Any]] = None):
        """
        装饰器方式订阅事件

        Args:
            event_pattern: 事件模式
            filter_criteria: 过滤条件

        Returns:
            装饰器函数
        """
        def decorator(func):
            self.subscribe(event_pattern, func, filter_criteria)
            return func
        return decorator

    def _process_events(self):
        """处理事件队列（异步模式）"""
        while self.running:
            try:
                event = self.event_queue.get(timeout=1.0)
                if event is None:  # 停止信号
                    break

                self._process_event_sync(event)
                self.event_queue.task_done()

            except queue.Empty:
                continue
            except Exception as e:
                logging.error(f"Error processing event: {e}")
                with self.lock:
                    self.stats["events_failed"] += 1

    def _process_event_sync(self, event: Event):
        """同步处理单个事件"""
        handlers_called = 0

        # 处理特定事件模式的处理器
        for pattern, handlers in self.handlers.items():
            if self._matches_pattern(event.name, pattern):
                for handler in handlers:
                    if handler.can_handle(event):
                        try:
                            if asyncio.iscoroutinefunction(handler.callback):
                                # 异步回调
                                asyncio.create_task(handler.callback(event))
                            else:
                                # 同步回调
                                self.executor.submit(handler.callback, event)
                            handlers_called += 1
                        except Exception as e:
                            logging.error(f"Error in event handler: {e}")

        # 处理全局处理器
        for handler in self.global_handlers:
            if handler.can_handle(event):
                try:
                    if asyncio.iscoroutinefunction(handler.callback):
                        asyncio.create_task(handler.callback(event))
                    else:
                        self.executor.submit(handler.callback, event)
                    handlers_called += 1
                except Exception as e:
                    logging.error(f"Error in global event handler: {e}")

        with self.lock:
            self.stats["events_processed"] += 1
            self.stats["handlers_called"] += handlers_called

    def _matches_pattern(self, event_name: str, pattern: str) -> bool:
        """
        检查事件名称是否匹配模式

        Args:
            event_name: 事件名称
            pattern: 模式（支持*通配符）

        Returns:
            是否匹配
        """
        if pattern == "*":
            return True

        # 简单的通配符匹配
        import fnmatch
        return fnmatch.fnmatch(event_name, pattern)

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        with self.lock:
            return self.stats.copy()

    def get_handlers_info(self) -> Dict[str, Any]:
        """获取处理器信息"""
        with self.lock:
            info = {}
            for pattern, handlers in self.handlers.items():
                info[pattern] = [
                    {
                        "call_count": h.call_count,
                        "last_called": h.last_called,
                        "error_count": len(h.errors)
                    }
                    for h in handlers
                ]
            return info

    def clear_stats(self):
        """清除统计信息"""
        with self.lock:
            self.stats = {k: 0 for k in self.stats.keys()}


# 全局事件总线实例
_event_bus_instance = None
_event_bus_lock = threading.Lock()


def get_event_bus(async_mode: bool = True) -> EventBus:
    """
    获取全局事件总线实例

    Args:
        async_mode: 是否异步模式

    Returns:
        EventBus实例
    """
    global _event_bus_instance

    if _event_bus_instance is None:
        with _event_bus_lock:
            if _event_bus_instance is None:
                _event_bus_instance = EventBus(async_mode=async_mode)
                _event_bus_instance.start()

    return _event_bus_instance


# 便捷函数
def publish_event(event: Union[Event, str], data: Any = None, **kwargs) -> str:
    """
    发布事件（便捷函数）

    Args:
        event: 事件对象或名称
        data: 事件数据
        **kwargs: 其他参数

    Returns:
        事件ID
    """
    return get_event_bus().publish(event, data, **kwargs)


def subscribe_event(event_pattern: str, callback: Callable[[Event], Any],
                   filter_criteria: Optional[Dict[str, Any]] = None) -> str:
    """
    订阅事件（便捷函数）

    Args:
        event_pattern: 事件模式
        callback: 回调函数
        filter_criteria: 过滤条件

    Returns:
        订阅ID
    """
    return get_event_bus().subscribe(event_pattern, callback, filter_criteria)



