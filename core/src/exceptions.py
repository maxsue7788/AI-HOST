# 异常处理模块
"""
MultimodalMind 异常处理系统

提供统一的异常类型、错误码管理和错误处理机制：
- 标准化的异常类
- 错误码体系
- 异常链追踪
- 错误恢复策略
"""

from typing import Any, Dict, Optional
import traceback
import json


class MultimodalError(Exception):
    """多模态系统基础异常类"""

    def __init__(self, message: str, error_code: Optional[str] = None,
                 details: Optional[Dict[str, Any]] = None,
                 cause: Optional[Exception] = None):
        """
        初始化异常

        Args:
            message: 错误消息
            error_code: 错误码
            details: 详细信息
            cause: 原因异常
        """
        super().__init__(message)
        self.message = message
        self.error_code = error_code or "UNKNOWN_ERROR"
        self.details = details or {}
        self.cause = cause
        self.timestamp = self._get_timestamp()
        self.traceback = self._get_traceback()

    def _get_timestamp(self) -> str:
        """获取时间戳"""
        from datetime import datetime
        return datetime.now().isoformat()

    def _get_traceback(self) -> str:
        """获取堆栈跟踪"""
        return "".join(traceback.format_exception(type(self), self, self.__traceback__))

    def to_dict(self) -> Dict[str, Any]:
        """转换为字典格式"""
        return {
            "error_type": self.__class__.__name__,
            "error_code": self.error_code,
            "message": self.message,
            "details": self.details,
            "timestamp": self.timestamp,
            "traceback": self.traceback,
            "cause": str(self.cause) if self.cause else None
        }

    def to_json(self) -> str:
        """转换为JSON字符串"""
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    def __str__(self) -> str:
        """字符串表示"""
        if self.error_code:
            return f"[{self.error_code}] {self.message}"
        return self.message


class ModuleError(MultimodalError):
    """模块相关异常"""

    def __init__(self, module_name: str, message: str,
                 error_code: Optional[str] = None, **kwargs):
        """
        初始化模块异常

        Args:
            module_name: 模块名称
            message: 错误消息
            error_code: 错误码
            **kwargs: 其他参数
        """
        super().__init__(
            message=f"Module '{module_name}': {message}",
            error_code=error_code or "MODULE_ERROR",
            details={"module": module_name, **kwargs}
        )
        self.module_name = module_name


class ValidationError(MultimodalError):
    """验证相关异常"""

    def __init__(self, field: str, value: Any, expected: str,
                 message: Optional[str] = None, **kwargs):
        """
        初始化验证异常

        Args:
            field: 字段名
            value: 实际值
            expected: 期望值描述
            message: 自定义消息
            **kwargs: 其他参数
        """
        if message is None:
            message = f"Validation failed for field '{field}': expected {expected}, got {value}"

        super().__init__(
            message=message,
            error_code="VALIDATION_ERROR",
            details={
                "field": field,
                "value": value,
                "expected": expected,
                **kwargs
            }
        )


class ConfigError(MultimodalError):
    """配置相关异常"""

    def __init__(self, message: str, config_path: Optional[str] = None, **kwargs):
        """
        初始化配置异常

        Args:
            message: 错误消息
            config_path: 配置文件路径
            **kwargs: 其他参数
        """
        super().__init__(
            message=message,
            error_code="CONFIG_ERROR",
            details={"config_path": config_path, **kwargs}
        )


class ResourceError(MultimodalError):
    """资源相关异常"""

    def __init__(self, resource_type: str, resource_name: str,
                 message: str, **kwargs):
        """
        初始化资源异常

        Args:
            resource_type: 资源类型
            resource_name: 资源名称
            message: 错误消息
            **kwargs: 其他参数
        """
        super().__init__(
            message=f"Resource {resource_type} '{resource_name}': {message}",
            error_code="RESOURCE_ERROR",
            details={
                "resource_type": resource_type,
                "resource_name": resource_name,
                **kwargs
            }
        )


class NetworkError(MultimodalError):
    """网络相关异常"""

    def __init__(self, url: str, operation: str, message: str,
                 status_code: Optional[int] = None, **kwargs):
        """
        初始化网络异常

        Args:
            url: 请求URL
            operation: 操作类型
            message: 错误消息
            status_code: HTTP状态码
            **kwargs: 其他参数
        """
        super().__init__(
            message=f"Network {operation} failed for '{url}': {message}",
            error_code="NETWORK_ERROR",
            details={
                "url": url,
                "operation": operation,
                "status_code": status_code,
                **kwargs
            }
        )


class ProcessingError(MultimodalError):
    """处理相关异常"""

    def __init__(self, stage: str, input_data: Any, message: str, **kwargs):
        """
        初始化处理异常

        Args:
            stage: 处理阶段
            input_data: 输入数据描述
            message: 错误消息
            **kwargs: 其他参数
        """
        super().__init__(
            message=f"Processing failed at stage '{stage}': {message}",
            error_code="PROCESSING_ERROR",
            details={
                "stage": stage,
                "input_data": str(input_data)[:200],  # 限制长度
                **kwargs
            }
        )


class TimeoutError(MultimodalError):
    """超时异常"""

    def __init__(self, operation: str, timeout: float, **kwargs):
        """
        初始化超时异常

        Args:
            operation: 操作名称
            timeout: 超时时间(秒)
            **kwargs: 其他参数
        """
        super().__init__(
            message=f"Operation '{operation}' timed out after {timeout}s",
            error_code="TIMEOUT_ERROR",
            details={"operation": operation, "timeout": timeout, **kwargs}
        )


# 错误码定义
ERROR_CODES = {
    # 通用错误
    "UNKNOWN_ERROR": "未知错误",
    "SYSTEM_ERROR": "系统错误",

    # 模块错误
    "MODULE_ERROR": "模块错误",
    "MODULE_NOT_FOUND": "模块未找到",
    "MODULE_LOAD_FAILED": "模块加载失败",
    "MODULE_INIT_FAILED": "模块初始化失败",

    # 配置错误
    "CONFIG_ERROR": "配置错误",
    "CONFIG_NOT_FOUND": "配置文件未找到",
    "CONFIG_INVALID": "配置无效",
    "CONFIG_LOAD_FAILED": "配置加载失败",

    # 验证错误
    "VALIDATION_ERROR": "验证错误",
    "VALIDATION_TYPE_ERROR": "类型验证错误",
    "VALIDATION_RANGE_ERROR": "范围验证错误",
    "VALIDATION_FORMAT_ERROR": "格式验证错误",

    # 资源错误
    "RESOURCE_ERROR": "资源错误",
    "RESOURCE_NOT_FOUND": "资源未找到",
    "RESOURCE_BUSY": "资源忙碌",
    "RESOURCE_EXHAUSTED": "资源耗尽",

    # 网络错误
    "NETWORK_ERROR": "网络错误",
    "NETWORK_TIMEOUT": "网络超时",
    "NETWORK_CONNECTION_ERROR": "网络连接错误",
    "NETWORK_SSL_ERROR": "网络SSL错误",

    # 处理错误
    "PROCESSING_ERROR": "处理错误",
    "PROCESSING_INVALID_INPUT": "无效输入",
    "PROCESSING_MODEL_ERROR": "模型处理错误",
    "PROCESSING_MEMORY_ERROR": "内存处理错误",

    # 超时错误
    "TIMEOUT_ERROR": "超时错误",
    "TIMEOUT_CONNECTION": "连接超时",
    "TIMEOUT_PROCESSING": "处理超时",
}


class ErrorHandler:
    """错误处理器"""

    def __init__(self):
        self._handlers = {}
        self._fallback_handler = None

    def register_handler(self, error_code: str, handler_func):
        """
        注册错误处理器

        Args:
            error_code: 错误码
            handler_func: 处理函数
        """
        self._handlers[error_code] = handler_func

    def set_fallback_handler(self, handler_func):
        """设置默认错误处理器"""
        self._fallback_handler = handler_func

    def handle_error(self, error: MultimodalError) -> Any:
        """
        处理错误

        Args:
            error: 错误实例

        Returns:
            处理结果
        """
        # 查找特定错误码的处理器
        handler = self._handlers.get(error.error_code)

        # 如果没有找到，使用默认处理器
        if handler is None:
            handler = self._fallback_handler

        # 如果有处理器，调用它
        if handler:
            try:
                return handler(error)
            except Exception as e:
                # 处理器本身出错，返回默认结果
                return self._default_error_handler(error, e)

        # 没有处理器，直接返回默认处理
        return self._default_error_handler(error)

    def _default_error_handler(self, error: MultimodalError, handler_error: Optional[Exception] = None):
        """默认错误处理器"""
        # 记录错误
        import logging
        logger = logging.getLogger("error_handler")
        logger.error(f"Unhandled error: {error}", exc_info=True)

        if handler_error:
            logger.error(f"Error handler failed: {handler_error}", exc_info=True)

        # 返回标准错误响应
        return {
            "success": False,
            "error": error.to_dict(),
            "timestamp": error.timestamp
        }


# 全局错误处理器实例
_global_error_handler = ErrorHandler()


def get_error_handler() -> ErrorHandler:
    """获取全局错误处理器"""
    return _global_error_handler


def handle_error(error: MultimodalError) -> Any:
    """
    处理错误（便捷函数）

    Args:
        error: 错误实例

    Returns:
        处理结果
    """
    return _global_error_handler.handle_error(error)


# 便捷的异常创建函数
def create_error(error_code: str, message: str, **details) -> MultimodalError:
    """
    创建错误实例

    Args:
        error_code: 错误码
        message: 错误消息
        **details: 详细信息

    Returns:
        错误实例
    """
    return MultimodalError(message, error_code, details)



