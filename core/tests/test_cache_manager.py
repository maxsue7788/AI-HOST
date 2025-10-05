# 缓存管理器测试
"""
测试缓存管理器的各项功能：
- 多后端支持（内存、文件、Redis）
- TTL过期机制
- 缓存统计
- 并发访问
"""

import unittest
import tempfile
import time
import threading
from pathlib import Path
from unittest.mock import Mock, patch

from core.src.cache_manager import (
    CacheManager, MemoryCacheBackend, FileCacheBackend,
    get_cache_manager, create_experience_buffer
)


class TestMemoryCacheBackend(unittest.TestCase):
    """内存缓存后端测试"""

    def setUp(self):
        """测试前准备"""
        self.backend = MemoryCacheBackend(max_size=100)

    def test_set_and_get(self):
        """测试设置和获取"""
        self.backend.set("key1", "value1")
        self.assertEqual(self.backend.get("key1"), "value1")

    def test_ttl_expiration(self):
        """测试TTL过期"""
        self.backend.set("key1", "value1", ttl=0.1)
        self.assertEqual(self.backend.get("key1"), "value1")

        time.sleep(0.2)
        self.assertIsNone(self.backend.get("key1"))

    def test_size_limit(self):
        """测试大小限制"""
        # 填充缓存到最大容量
        for i in range(110):  # 超过max_size
            self.backend.set(f"key{i}", f"value{i}")

        self.assertLessEqual(self.backend.size(), 100)

    def test_delete_and_exists(self):
        """测试删除和存在检查"""
        self.backend.set("key1", "value1")
        self.assertTrue(self.backend.exists("key1"))

        self.assertTrue(self.backend.delete("key1"))
        self.assertFalse(self.backend.exists("key1"))
        self.assertIsNone(self.backend.get("key1"))

    def test_clear(self):
        """测试清空缓存"""
        self.backend.set("key1", "value1")
        self.backend.set("key2", "value2")

        self.assertEqual(self.backend.size(), 2)
        self.assertTrue(self.backend.clear())
        self.assertEqual(self.backend.size(), 0)


class TestFileCacheBackend(unittest.TestCase):
    """文件缓存后端测试"""

    def setUp(self):
        """测试前准备"""
        self.temp_dir = tempfile.mkdtemp()
        self.backend = FileCacheBackend(cache_dir=self.temp_dir, max_size=100)

    def tearDown(self):
        """测试后清理"""
        import shutil
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_file_persistence(self):
        """测试文件持久性"""
        self.backend.set("key1", "value1")
        self.assertEqual(self.backend.get("key1"), "value1")

        # 创建新的后端实例，模拟程序重启
        new_backend = FileCacheBackend(cache_dir=self.temp_dir, max_size=100)
        self.assertEqual(new_backend.get("key1"), "value1")


class TestCacheManager(unittest.TestCase):
    """缓存管理器测试"""

    def setUp(self):
        """测试前准备"""
        self.cache = CacheManager(backend="memory", config={"max_size": 100})

    def test_basic_operations(self):
        """测试基本操作"""
        # 测试设置和获取
        self.cache.set("key1", "value1")
        self.assertEqual(self.cache.get("key1"), "value1")

        # 测试不存在的键
        self.assertIsNone(self.cache.get("nonexistent"))

        # 测试默认值
        self.assertEqual(self.cache.get("nonexistent", "default"), "default")

    def test_get_or_set(self):
        """测试获取或设置"""
        # 测试设置新值
        result = self.cache.get_or_set("key1", lambda: "computed_value")
        self.assertEqual(result, "computed_value")
        self.assertEqual(self.cache.get("key1"), "computed_value")

        # 测试获取现有值
        result = self.cache.get_or_set("key1", lambda: "should_not_compute")
        self.assertEqual(result, "computed_value")

    def test_memoize_decorator(self):
        """测试缓存装饰器"""
        call_count = 0

        @self.cache.memoize(ttl=1.0)
        def expensive_function(x):
            nonlocal call_count
            call_count += 1
            return x * 2

        # 第一次调用
        result1 = expensive_function(5)
        self.assertEqual(result1, 10)
        self.assertEqual(call_count, 1)

        # 第二次调用（应该从缓存获取）
        result2 = expensive_function(5)
        self.assertEqual(result2, 10)
        self.assertEqual(call_count, 1)  # 调用次数不变

        # 不同参数
        result3 = expensive_function(3)
        self.assertEqual(result3, 6)
        self.assertEqual(call_count, 2)

    def test_statistics(self):
        """测试统计信息"""
        self.cache.set("key1", "value1")
        self.cache.get("key1")
        self.cache.get("nonexistent")

        stats = self.cache.get_stats()
        self.assertEqual(stats["size"], 1)
        self.assertGreaterEqual(stats["hits"], 1)
        self.assertGreaterEqual(stats["misses"], 1)

    def test_hooks(self):
        """测试钩子函数"""
        pre_hook_calls = []
        post_hook_calls = []

        def pre_hook(operation, key, *args):
            pre_hook_calls.append((operation, key))

        def post_hook(operation, key, result):
            post_hook_calls.append((operation, key, result))

        self.cache.add_pre_hook(pre_hook)
        self.cache.add_post_hook(post_hook)

        self.cache.set("key1", "value1")
        result = self.cache.get("key1")

        self.assertIn(("set", "key1"), pre_hook_calls)
        self.assertIn(("get", "key1"), pre_hook_calls)
        self.assertIn(("set", "key1", True), post_hook_calls)
        self.assertIn(("get", "key1", "value1"), post_hook_calls)


class TestCacheManagerIntegration(unittest.TestCase):
    """缓存管理器集成测试"""

    def test_different_backends(self):
        """测试不同后端"""
        # 内存后端
        memory_cache = CacheManager(backend="memory")
        memory_cache.set("key1", "value1")
        self.assertEqual(memory_cache.get("key1"), "value1")

        # 文件后端
        temp_dir = tempfile.mkdtemp()
        try:
            file_cache = CacheManager(
                backend="file",
                config={"cache_dir": temp_dir}
            )
            file_cache.set("key2", "value2")
            self.assertEqual(file_cache.get("key2"), "value2")
        finally:
            import shutil
            shutil.rmtree(temp_dir, ignore_errors=True)

    @patch('redis.Redis')
    def test_redis_backend_mock(self, mock_redis):
        """测试Redis后端（模拟）"""
        mock_instance = Mock()
        mock_redis.return_value = mock_instance
        mock_instance.ping.return_value = True

        redis_cache = CacheManager(
            backend="redis",
            config={"host": "localhost", "port": 6379}
        )

        # 验证Redis实例被创建
        mock_redis.assert_called_once()

    def test_concurrent_access(self):
        """测试并发访问"""
        cache = CacheManager(backend="memory")
        results = []

        def worker(worker_id):
            for i in range(100):
                key = f"worker_{worker_id}_key_{i}"
                cache.set(key, f"value_{i}")
                value = cache.get(key)
                results.append(value == f"value_{i}")

        # 启动多个线程
        threads = []
        for i in range(5):
            thread = threading.Thread(target=worker, args=(i,))
            threads.append(thread)
            thread.start()

        # 等待所有线程完成
        for thread in threads:
            thread.join()

        # 验证所有操作都成功
        self.assertTrue(all(results))

    def test_global_cache_manager(self):
        """测试全局缓存管理器"""
        # 获取全局实例
        cache1 = get_cache_manager()
        cache2 = get_cache_manager()

        # 应该是同一个实例
        self.assertIs(cache1, cache2)

        # 测试功能
        cache1.set("global_key", "global_value")
        self.assertEqual(cache2.get("global_key"), "global_value")


class TestExperienceBuffer(unittest.TestCase):
    """经验缓冲区测试"""

    def test_standard_buffer(self):
        """测试标准经验缓冲区"""
        buffer = create_experience_buffer(10, prioritized=False)

        # 添加经验
        for i in range(12):  # 超过容量
            buffer.add(f"state{i}", f"action{i}", i * 0.1, f"next_state{i}", i % 2 == 0)

        self.assertEqual(len(buffer), 10)

        # 采样
        states, actions, rewards, next_states, dones = buffer.sample(5)
        self.assertEqual(len(states), 5)
        self.assertEqual(len(actions), 5)

    def test_prioritized_buffer(self):
        """测试优先级经验缓冲区"""
        buffer = create_experience_buffer(10, prioritized=True)

        # 添加具有不同优先级的经验
        for i in range(10):
            priority = i + 1  # 优先级从1到10
            buffer.add(f"state{i}", f"action{i}", i * 0.1, f"next_state{i}", i % 2 == 0, priority)

        # 更新优先级
        buffer.update_priorities([0, 1], [100, 200])

        # 采样
        states, actions, rewards, next_states, dones, weights, indices = buffer.sample(5)
        self.assertEqual(len(states), 5)
        self.assertEqual(len(weights), 5)


if __name__ == '__main__':
    unittest.main()



