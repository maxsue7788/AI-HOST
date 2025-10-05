# 缓存管理器
"""
MultimodalMind 缓存管理系统

提供高效的缓存解决方案：
- 多后端支持（内存、Redis、文件）
- TTL过期机制
- 缓存统计和监控
- 缓存一致性保证
- 分布式缓存支持
"""

import time
import hashlib
import threading
from typing import Any, Dict, List, Optional, Union, Callable
from dataclasses import dataclass, field
from abc import ABC, abstractmethod
import pickle
import json
import os


@dataclass
class CacheItem:
    """缓存项"""
    key: str
    value: Any
    timestamp: float = field(default_factory=time.time)
    ttl: Optional[float] = None  # 生存时间(秒)
    access_count: int = 0
    last_access: float = field(default_factory=time.time)

    def is_expired(self) -> bool:
        """检查是否过期"""
        if self.ttl is None:
            return False
        return time.time() - self.timestamp > self.ttl

    def touch(self):
        """更新访问时间"""
        self.last_access = time.time()
        self.access_count += 1


class CacheBackend(ABC):
    """缓存后端基类"""

    @abstractmethod
    def get(self, key: str) -> Optional[Any]:
        """获取缓存值"""
        pass

    @abstractmethod
    def set(self, key: str, value: Any, ttl: Optional[float] = None) -> bool:
        """设置缓存值"""
        pass

    @abstractmethod
    def delete(self, key: str) -> bool:
        """删除缓存项"""
        pass

    @abstractmethod
    def exists(self, key: str) -> bool:
        """检查缓存项是否存在"""
        pass

    @abstractmethod
    def clear(self) -> bool:
        """清空缓存"""
        pass

    @abstractmethod
    def size(self) -> int:
        """获取缓存大小"""
        pass


class MemoryCacheBackend(CacheBackend):
    """内存缓存后端"""

    def __init__(self, max_size: int = 1000):
        """
        初始化内存缓存

        Args:
            max_size: 最大缓存项数量
        """
        self.max_size = max_size
        self._cache: Dict[str, CacheItem] = {}
        self._lock = threading.RLock()

    def get(self, key: str) -> Optional[Any]:
        """获取缓存值"""
        with self._lock:
            self._cleanup_expired()
            if key in self._cache:
                item = self._cache[key]
                if not item.is_expired():
                    item.touch()
                    return item.value
                else:
                    del self._cache[key]
        return None

    def set(self, key: str, value: Any, ttl: Optional[float] = None) -> bool:
        """设置缓存值"""
        with self._lock:
            self._cleanup_expired()

            # 检查容量限制
            if len(self._cache) >= self.max_size and key not in self._cache:
                self._evict_lru()

            self._cache[key] = CacheItem(key=key, value=value, ttl=ttl)
            return True

    def delete(self, key: str) -> bool:
        """删除缓存项"""
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                return True
        return False

    def exists(self, key: str) -> bool:
        """检查缓存项是否存在"""
        with self._lock:
            self._cleanup_expired()
            return key in self._cache and not self._cache[key].is_expired()

    def clear(self) -> bool:
        """清空缓存"""
        with self._lock:
            self._cache.clear()
            return True

    def size(self) -> int:
        """获取缓存大小"""
        with self._lock:
            self._cleanup_expired()
            return len(self._cache)

    def _cleanup_expired(self):
        """清理过期项"""
        expired_keys = [
            key for key, item in self._cache.items()
            if item.is_expired()
        ]
        for key in expired_keys:
            del self._cache[key]

    def _evict_lru(self):
        """LRU淘汰策略"""
        if not self._cache:
            return

        # 找到最少访问的项目
        lru_key = min(
            self._cache.keys(),
            key=lambda k: self._cache[k].last_access
        )
        del self._cache[lru_key]


class FileCacheBackend(CacheBackend):
    """文件缓存后端"""

    def __init__(self, cache_dir: str = ".cache", max_size: int = 10000):
        """
        初始化文件缓存

        Args:
            cache_dir: 缓存目录
            max_size: 最大文件数量
        """
        self.cache_dir = cache_dir
        self.max_size = max_size
        self._lock = threading.RLock()

        # 创建缓存目录
        os.makedirs(cache_dir, exist_ok=True)

    def _get_file_path(self, key: str) -> str:
        """获取文件路径"""
        # 使用key的哈希值作为文件名
        key_hash = hashlib.md5(key.encode()).hexdigest()
        return os.path.join(self.cache_dir, f"{key_hash}.cache")

    def _load_item(self, file_path: str) -> Optional[CacheItem]:
        """从文件加载缓存项"""
        try:
            with open(file_path, 'rb') as f:
                data = pickle.load(f)
                if isinstance(data, CacheItem) and not data.is_expired():
                    return data
        except (FileNotFoundError, pickle.PickleError, EOFError):
            pass
        return None

    def _save_item(self, file_path: str, item: CacheItem):
        """保存缓存项到文件"""
        try:
            with open(file_path, 'wb') as f:
                pickle.dump(item, f)
        except Exception:
            pass

    def get(self, key: str) -> Optional[Any]:
        """获取缓存值"""
        with self._lock:
            file_path = self._get_file_path(key)
            item = self._load_item(file_path)
            if item:
                item.touch()
                self._save_item(file_path, item)  # 更新访问时间
                return item.value
        return None

    def set(self, key: str, value: Any, ttl: Optional[float] = None) -> bool:
        """设置缓存值"""
        with self._lock:
            self._cleanup_expired()

            # 检查容量限制
            files = os.listdir(self.cache_dir)
            if len(files) >= self.max_size:
                self._evict_lru()

            file_path = self._get_file_path(key)
            item = CacheItem(key=key, value=value, ttl=ttl)
            self._save_item(file_path, item)
            return True

    def delete(self, key: str) -> bool:
        """删除缓存项"""
        with self._lock:
            file_path = self._get_file_path(key)
            if os.path.exists(file_path):
                os.remove(file_path)
                return True
        return False

    def exists(self, key: str) -> bool:
        """检查缓存项是否存在"""
        with self._lock:
            file_path = self._get_file_path(key)
            item = self._load_item(file_path)
            return item is not None

    def clear(self) -> bool:
        """清空缓存"""
        with self._lock:
            try:
                for filename in os.listdir(self.cache_dir):
                    file_path = os.path.join(self.cache_dir, filename)
                    if os.path.isfile(file_path):
                        os.remove(file_path)
                return True
            except Exception:
                return False

    def size(self) -> int:
        """获取缓存大小"""
        with self._lock:
            self._cleanup_expired()
            return len([f for f in os.listdir(self.cache_dir)
                       if os.path.isfile(os.path.join(self.cache_dir, f))])

    def _cleanup_expired(self):
        """清理过期文件"""
        try:
            for filename in os.listdir(self.cache_dir):
                file_path = os.path.join(self.cache_dir, filename)
                if os.path.isfile(file_path):
                    item = self._load_item(file_path)
                    if item is None or item.is_expired():
                        os.remove(file_path)
        except Exception:
            pass

    def _evict_lru(self):
        """LRU淘汰策略"""
        try:
            files = []
            for filename in os.listdir(self.cache_dir):
                file_path = os.path.join(self.cache_dir, filename)
                if os.path.isfile(file_path):
                    item = self._load_item(file_path)
                    if item:
                        files.append((file_path, item.last_access))

            if files:
                # 删除最久未访问的文件
                files.sort(key=lambda x: x[1])
                os.remove(files[0][0])
        except Exception:
            pass


class RedisCacheBackend(CacheBackend):
    """Redis缓存后端"""

    def __init__(self, host: str = "localhost", port: int = 6379,
                 db: int = 0, password: Optional[str] = None,
                 key_prefix: str = "mm_cache:"):
        """
        初始化Redis缓存

        Args:
            host: Redis主机
            port: Redis端口
            db: 数据库编号
            password: 密码
            key_prefix: 键前缀
        """
        self.key_prefix = key_prefix
        self._redis = None

        try:
            import redis
            self._redis = redis.Redis(
                host=host,
                port=port,
                db=db,
                password=password,
                decode_responses=False  # 使用bytes
            )
            # 测试连接
            self._redis.ping()
        except ImportError:
            raise ImportError("redis package is required for RedisCacheBackend")
        except Exception as e:
            raise ConnectionError(f"Failed to connect to Redis: {e}")

    def _make_key(self, key: str) -> str:
        """生成Redis键"""
        return f"{self.key_prefix}{key}"

    def get(self, key: str) -> Optional[Any]:
        """获取缓存值"""
        try:
            redis_key = self._make_key(key)
            data = self._redis.get(redis_key)
            if data:
                item = pickle.loads(data)
                if not item.is_expired():
                    item.touch()
                    # 重新保存以更新访问时间
                    self._redis.set(redis_key, pickle.dumps(item), ex=item.ttl)
                    return item.value
                else:
                    self._redis.delete(redis_key)
        except Exception:
            pass
        return None

    def set(self, key: str, value: Any, ttl: Optional[float] = None) -> bool:
        """设置缓存值"""
        try:
            redis_key = self._make_key(key)
            item = CacheItem(key=key, value=value, ttl=ttl)
            data = pickle.dumps(item)
            if ttl:
                self._redis.set(redis_key, data, ex=int(ttl))
            else:
                self._redis.set(redis_key, data)
            return True
        except Exception:
            return False

    def delete(self, key: str) -> bool:
        """删除缓存项"""
        try:
            redis_key = self._make_key(key)
            return bool(self._redis.delete(redis_key))
        except Exception:
            return False

    def exists(self, key: str) -> bool:
        """检查缓存项是否存在"""
        try:
            redis_key = self._make_key(key)
            return bool(self._redis.exists(redis_key))
        except Exception:
            return False

    def clear(self) -> bool:
        """清空缓存"""
        try:
            keys = self._redis.keys(f"{self.key_prefix}*")
            if keys:
                return bool(self._redis.delete(*keys))
            return True
        except Exception:
            return False

    def size(self) -> int:
        """获取缓存大小"""
        try:
            return len(self._redis.keys(f"{self.key_prefix}*"))
        except Exception:
            return 0


class CacheManager:
    """缓存管理器"""

    def __init__(self, backend: Union[str, CacheBackend] = "memory",
                 config: Optional[Dict[str, Any]] = None):
        """
        初始化缓存管理器

        Args:
            backend: 缓存后端 ("memory", "file", "redis") 或 CacheBackend实例
            config: 后端配置
        """
        self.config = config or {}
        self.backend = self._create_backend(backend)
        self._stats = {
            "hits": 0,
            "misses": 0,
            "sets": 0,
            "deletes": 0,
            "errors": 0
        }
        self._lock = threading.RLock()
        self._pre_hooks: List[Callable] = []
        self._post_hooks: List[Callable] = []

    def _create_backend(self, backend: Union[str, CacheBackend]) -> CacheBackend:
        """创建缓存后端"""
        if isinstance(backend, CacheBackend):
            return backend

        backend_name = backend.lower()

        if backend_name == "memory":
            max_size = self.config.get("max_size", 1000)
            return MemoryCacheBackend(max_size=max_size)

        elif backend_name == "file":
            cache_dir = self.config.get("cache_dir", ".cache")
            max_size = self.config.get("max_size", 10000)
            return FileCacheBackend(cache_dir=cache_dir, max_size=max_size)

        elif backend_name == "redis":
            redis_config = self.config.get("redis", {})
            return RedisCacheBackend(**redis_config)

        else:
            raise ValueError(f"Unsupported cache backend: {backend}")

    def add_pre_hook(self, hook: Callable):
        """添加前置钩子"""
        self._pre_hooks.append(hook)

    def add_post_hook(self, hook: Callable):
        """添加后置钩子"""
        self._post_hooks.append(hook)

    def get(self, key: str, default: Any = None) -> Any:
        """
        获取缓存值

        Args:
            key: 缓存键
            default: 默认值

        Returns:
            缓存值或默认值
        """
        # 执行前置钩子
        for hook in self._pre_hooks:
            hook("get", key)

        try:
            with self._lock:
                value = self.backend.get(key)
                if value is not None:
                    self._stats["hits"] += 1
                else:
                    self._stats["misses"] += 1
                    value = default
        except Exception as e:
            self._stats["errors"] += 1
            value = default

        # 执行后置钩子
        for hook in self._post_hooks:
            hook("get", key, value)

        return value

    def set(self, key: str, value: Any, ttl: Optional[float] = None) -> bool:
        """
        设置缓存值

        Args:
            key: 缓存键
            value: 缓存值
            ttl: 生存时间(秒)

        Returns:
            是否成功
        """
        # 执行前置钩子
        for hook in self._pre_hooks:
            hook("set", key, value, ttl)

        try:
            with self._lock:
                success = self.backend.set(key, value, ttl)
                if success:
                    self._stats["sets"] += 1
        except Exception as e:
            self._stats["errors"] += 1
            success = False

        # 执行后置钩子
        for hook in self._post_hooks:
            hook("set", key, value, success)

        return success

    def delete(self, key: str) -> bool:
        """
        删除缓存项

        Args:
            key: 缓存键

        Returns:
            是否成功
        """
        # 执行前置钩子
        for hook in self._pre_hooks:
            hook("delete", key)

        try:
            with self._lock:
                success = self.backend.delete(key)
                if success:
                    self._stats["deletes"] += 1
        except Exception as e:
            self._stats["errors"] += 1
            success = False

        # 执行后置钩子
        for hook in self._post_hooks:
            hook("delete", key, success)

        return success

    def exists(self, key: str) -> bool:
        """
        检查缓存项是否存在

        Args:
            key: 缓存键

        Returns:
            是否存在
        """
        try:
            with self._lock:
                return self.backend.exists(key)
        except Exception:
            return False

    def clear(self) -> bool:
        """
        清空缓存

        Returns:
            是否成功
        """
        try:
            with self._lock:
                return self.backend.clear()
        except Exception:
            return False

    def size(self) -> int:
        """
        获取缓存大小

        Returns:
            缓存项数量
        """
        try:
            with self._lock:
                return self.backend.size()
        except Exception:
            return 0

    def get_or_set(self, key: str, default_func: Callable[[], Any],
                   ttl: Optional[float] = None) -> Any:
        """
        获取缓存值，如果不存在则设置

        Args:
            key: 缓存键
            default_func: 默认值生成函数
            ttl: 生存时间

        Returns:
            缓存值
        """
        value = self.get(key)
        if value is None:
            value = default_func()
            self.set(key, value, ttl)
        return value

    def get_stats(self) -> Dict[str, Any]:
        """
        获取缓存统计信息

        Returns:
            统计信息字典
        """
        with self._lock:
            stats = self._stats.copy()
            stats["size"] = self.size()
            stats["hit_rate"] = (
                stats["hits"] / (stats["hits"] + stats["misses"])
                if (stats["hits"] + stats["misses"]) > 0 else 0.0
            )
            return stats

    def memoize(self, ttl: Optional[float] = None):
        """
        缓存装饰器

        Args:
            ttl: 生存时间

        Returns:
            装饰器函数
        """
        def decorator(func):
            def wrapper(*args, **kwargs):
                # 生成缓存键
                key_parts = [func.__name__]
                key_parts.extend(str(arg) for arg in args)
                key_parts.extend(f"{k}:{v}" for k, v in sorted(kwargs.items()))
                key = hashlib.md5("|".join(key_parts).encode()).hexdigest()

                # 尝试从缓存获取
                result = self.get(key)
                if result is not None:
                    return result

                # 执行函数并缓存结果
                result = func(*args, **kwargs)
                self.set(key, result, ttl)
                return result

            return wrapper
        return decorator


# 全局缓存管理器实例
_cache_manager_instance = None
_cache_manager_lock = threading.Lock()


def get_cache_manager(backend: Union[str, CacheBackend] = "memory",
                     config: Optional[Dict[str, Any]] = None) -> CacheManager:
    """
    获取全局缓存管理器实例

    Args:
        backend: 缓存后端
        config: 配置字典

    Returns:
        CacheManager实例
    """
    global _cache_manager_instance

    if _cache_manager_instance is None:
        with _cache_manager_lock:
            if _cache_manager_instance is None:
                _cache_manager_instance = CacheManager(backend=backend, config=config)

    return _cache_manager_instance



