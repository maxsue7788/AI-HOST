# 异常处理测试
"""
测试异常处理系统的各项功能：
- 异常类的创建和转换
- 错误处理器注册和调用
- 异常链追踪
- 错误码管理
"""

import unittest
import json
from unittest.mock import Mock, patch

from core.src.exceptions import (
    MultimodalError,
    ModuleError,
    ValidationError,
    ConfigError,
    ResourceError,
    NetworkError,
    ProcessingError,
    TimeoutError,
    ErrorHandler,
    get_error_handler,
    handle_error,
    create_error
)


class TestExceptions(unittest.TestCase):
    """异常类测试"""

    def test_multimodal_error_creation(self):
        """测试多模态异常创建"""
        error = MultimodalError("Test error", "TEST_001", {"key": "value"})

        self.assertEqual(error.message, "Test error")
        self.assertEqual(error.error_code, "TEST_001")
        self.assertEqual(error.details, {"key": "value"})
        self.assertIn("timestamp", dir(error))
        self.assertIn("traceback", dir(error))

    def test_multimodal_error_str(self):
        """测试异常字符串表示"""
        error = MultimodalError("Test error", "TEST_001")
        str_repr = str(error)
        self.assertIn("TEST_001", str_repr)
        self.assertIn("Test error", str_repr)

    def test_multimodal_error_to_dict(self):
        """测试异常字典转换"""
        error = MultimodalError("Test error", "TEST_001", {"param": "value"})
        error_dict = error.to_dict()

        self.assertEqual(error_dict["error_type"], "MultimodalError")
        self.assertEqual(error_dict["error_code"], "TEST_001")
        self.assertEqual(error_dict["message"], "Test error")
        self.assertEqual(error_dict["details"], {"param": "value"})
        self.assertIn("timestamp", error_dict)
        self.assertIn("traceback", error_dict)

    def test_multimodal_error_to_json(self):
        """测试异常JSON转换"""
        error = MultimodalError("Test error", "TEST_001")
        json_str = error.to_json()

        # 验证是有效的JSON
        parsed = json.loads(json_str)
        self.assertEqual(parsed["error_type"], "MultimodalError")
        self.assertEqual(parsed["error_code"], "TEST_001")

    def test_module_error(self):
        """测试模块异常"""
        error = ModuleError("fusion", "Fusion failed", "MODULE_001", {"input_size": 512})

        self.assertEqual(error.module_name, "fusion")
        self.assertIn("fusion", error.message)
        self.assertEqual(error.error_code, "MODULE_001")
        self.assertEqual(error.details["module"], "fusion")

    def test_validation_error(self):
        """测试验证异常"""
        error = ValidationError("age", 200, "must be between 0-150", {"max_allowed": 150})

        self.assertIn("age", error.message)
        self.assertIn("200", error.message)
        self.assertIn("0-150", error.message)
        self.assertEqual(error.details["field"], "age")
        self.assertEqual(error.details["value"], 200)
        self.assertEqual(error.details["expected"], "must be between 0-150")

    def test_config_error(self):
        """测试配置异常"""
        error = ConfigError("Config load failed", "config.yaml", {"line": 10})

        self.assertIn("Config load failed", error.message)
        self.assertEqual(error.details["config_path"], "config.yaml")

    def test_resource_error(self):
        """测试资源异常"""
        error = ResourceError("gpu", "GPU:0", "Out of memory", {"requested": "8GB", "available": "4GB"})

        self.assertIn("gpu", error.message)
        self.assertIn("GPU:0", error.message)
        self.assertEqual(error.details["resource_type"], "gpu")
        self.assertEqual(error.details["resource_name"], "GPU:0")

    def test_network_error(self):
        """测试网络异常"""
        error = NetworkError("api.example.com", "POST", "Connection timeout", 408)

        self.assertIn("api.example.com", error.message)
        self.assertIn("POST", error.message)
        self.assertEqual(error.details["url"], "api.example.com")
        self.assertEqual(error.details["operation"], "POST")
        self.assertEqual(error.details["status_code"], 408)

    def test_processing_error(self):
        """测试处理异常"""
        error = ProcessingError("text_encoding", "input_text", "Invalid encoding", {"encoding": "utf-8"})

        self.assertIn("text_encoding", error.message)
        self.assertIn("Invalid encoding", error.message)
        self.assertEqual(error.details["stage"], "text_encoding")

    def test_timeout_error(self):
        """测试超时异常"""
        error = TimeoutError("inference", 30.5, {"model": "bert"})

        self.assertIn("inference", error.message)
        self.assertIn("30.5", error.message)
        self.assertEqual(error.details["operation"], "inference")
        self.assertEqual(error.details["timeout"], 30.5)


class TestErrorHandler(unittest.TestCase):
    """错误处理器测试"""

    def setUp(self):
        """测试前准备"""
        self.handler = ErrorHandler()
        self.mock_handler = Mock(return_value={"handled": True})

    def test_register_handler(self):
        """测试处理器注册"""
        self.handler.register_handler("TEST_ERROR", self.mock_handler)

        # 验证处理器已注册
        self.assertIn("TEST_ERROR", self.handler._handlers)

    def test_handle_error_with_registered_handler(self):
        """测试使用注册的处理器处理错误"""
        self.handler.register_handler("TEST_ERROR", self.mock_handler)

        error = MultimodalError("Test error", "TEST_ERROR")
        result = self.handler.handle_error(error)

        self.mock_handler.assert_called_once_with(error)
        self.assertEqual(result, {"handled": True})

    def test_handle_error_with_fallback_handler(self):
        """测试使用默认处理器处理错误"""
        fallback_handler = Mock(return_value={"fallback": True})
        self.handler.set_fallback_handler(fallback_handler)

        error = MultimodalError("Test error", "UNKNOWN_ERROR")
        result = self.handler.handle_error(error)

        fallback_handler.assert_called_once_with(error)
        self.assertEqual(result, {"fallback": True})

    def test_handle_error_without_handler(self):
        """测试没有处理器时的错误处理"""
        error = MultimodalError("Test error", "UNKNOWN_ERROR")
        result = self.handler.handle_error(error)

        # 应该返回标准错误响应
        self.assertIn("success", result)
        self.assertFalse(result["success"])
        self.assertEqual(result["error"]["error_code"], "UNKNOWN_ERROR")

    def test_handler_exception_handling(self):
        """测试处理器异常处理"""
        # 创建一个会抛出异常的处理器
        def failing_handler(error):
            raise Exception("Handler failed")

        self.handler.register_handler("TEST_ERROR", failing_handler)

        error = MultimodalError("Test error", "TEST_ERROR")
        result = self.handler.handle_error(error)

        # 应该返回错误响应，包含处理器异常信息
        self.assertIn("success", result)
        self.assertFalse(result["success"])
        self.assertIn("error", result)

    def test_get_error_handler(self):
        """测试获取全局错误处理器"""
        handler = get_error_handler()
        self.assertIsInstance(handler, ErrorHandler)

        # 验证是单例
        handler2 = get_error_handler()
        self.assertIs(handler, handler2)

    def test_handle_error_function(self):
        """测试便捷的handle_error函数"""
        error = MultimodalError("Test error", "TEST_ERROR")
        result = handle_error(error)

        # 应该返回标准错误响应
        self.assertIn("success", result)
        self.assertFalse(result["success"])

    def test_create_error_function(self):
        """测试create_error便捷函数"""
        error = create_error("TEST_ERROR", "Test message", param="value")

        self.assertEqual(error.error_code, "TEST_ERROR")
        self.assertEqual(error.message, "Test message")
        self.assertEqual(error.details, {"param": "value"})


class TestErrorIntegration(unittest.TestCase):
    """异常集成测试"""

    def test_error_chain(self):
        """测试异常链"""
        try:
            try:
                raise ValueError("Original error")
            except ValueError as e:
                raise MultimodalError("Wrapped error", "CHAIN_TEST", cause=e)
        except MultimodalError as e:
            self.assertIsInstance(e.cause, ValueError)
            self.assertEqual(str(e.cause), "Original error")

    def test_error_logging(self):
        """测试错误日志记录"""
        error = MultimodalError("Test error for logging", "LOG_TEST")

        # 验证错误包含完整的堆栈跟踪
        self.assertIn("traceback", error.to_dict())
        self.assertIn("timestamp", error.to_dict())

    def test_error_serialization(self):
        """测试错误序列化"""
        original_error = MultimodalError(
            "Serialization test",
            "SERIALIZE_TEST",
            {"test_data": "value", "number": 42}
        )

        # 序列化为JSON
        json_str = original_error.to_json()
        parsed_data = json.loads(json_str)

        # 验证关键字段
        self.assertEqual(parsed_data["error_code"], "SERIALIZE_TEST")
        self.assertEqual(parsed_data["message"], "Serialization test")
        self.assertEqual(parsed_data["details"]["test_data"], "value")
        self.assertEqual(parsed_data["details"]["number"], 42)


if __name__ == '__main__':
    unittest.main()



