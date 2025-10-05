# MultimodalMind 多模态日志器
"""
提供统一的日志记录接口，支持：
- 结构化JSON日志
- 多级别日志控制
- 上下文信息记录
- 性能监控集成
"""

import json
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional
import threading
from concurrent.futures import ThreadPoolExecutor

try:
    from loguru import logger as loguru_logger
    HAS_LOGURU = True
except ImportError:
    HAS_LOGURU = False
    import logging as fallback_logger


class MultimodalLogger:
    """多模态日志器主类"""

    def __init__(self, module_name: str, config_path: Optional[str] = None):
        """
        初始化日志器

        Args:
            module_name: 模块名称
            config_path: 配置文件路径
        """
        self.module_name = module_name
        self.config_path = config_path or "logs/system/config/logging_config.yaml"

        # 加载配置
        self.config = self._load_config()

        # 初始化日志器
        if HAS_LOGURU:
            self._setup_loguru()
        else:
            self._setup_standard_logging()

        # 性能监控
        self._operation_times = {}
        self._lock = threading.Lock()

    def _load_config(self) -> Dict[str, Any]:
        """加载日志配置"""
        try:
            import yaml
            config_file = Path(self.config_path)
            if config_file.exists():
                with open(config_file, 'r', encoding='utf-8') as f:
                    return yaml.safe_load(f)
        except ImportError:
            pass
        except Exception as e:
            print(f"Warning: Failed to load config {self.config_path}: {e}")

        # 默认配置
        return {
            "log_levels": {"default": "INFO", "modules": {}},
            "log_format": {"json_format": True},
            "log_storage": {"backend": "file", "base_dir": "logs"}
        }

    def _setup_loguru(self):
        """设置Loguru日志器"""
        from loguru import logger

        # 获取日志级别
        level = self.config.get("log_levels", {}).get("modules", {}).get(
            self.module_name,
            self.config.get("log_levels", {}).get("default", "INFO")
        )

        # 日志格式
        if self.config.get("log_format", {}).get("json_format", True):
            # JSON格式：使用预定义格式字符串
            log_format = '<green>{{time:YYYY-MM-DD HH:mm:ss.SSS}}</green> | <level>{{level: <8}}</level> | <cyan>{module}</cyan> | <level>{{message}}</level>'.format(module=self.module_name)
        else:
            # 文本格式
            log_format = "{time:YYYY-MM-DD HH:mm:ss.SSS} | {level} | {module} | {message}".format(module=self.module_name)

        # 创建日志目录
        log_dir = Path(self.config.get("log_storage", {}).get("base_dir", "logs"))
        log_dir.mkdir(parents=True, exist_ok=True)

        # 添加文件处理器
        log_file = log_dir / f"{self.module_name}.log"
        logger.add(
            log_file,
            level=level,
            format=log_format,
            rotation="100 MB",
            retention="30 days",
            compression="gz"
        )

        # 添加控制台处理器
        logger.add(
            sys.stdout,
            level=level,
            format=log_format,
            colorize=True
        )

        self.logger = logger

    def _setup_standard_logging(self):
        """设置标准logging日志器"""
        self.logger = logging.getLogger(self.module_name)

        # 获取日志级别
        level_map = {
            "DEBUG": logging.DEBUG,
            "INFO": logging.INFO,
            "WARNING": logging.WARNING,
            "ERROR": logging.ERROR,
            "CRITICAL": logging.CRITICAL
        }

        level = self.config.get("log_levels", {}).get("modules", {}).get(
            self.module_name,
            self.config.get("log_levels", {}).get("default", "INFO")
        )
        self.logger.setLevel(level_map.get(level, logging.INFO))

        # 创建格式器
        if self.config.get("log_format", {}).get("json_format", True):
            formatter = logging.Formatter(
                '{"timestamp": "%(asctime)s", "level": "%(levelname)s", '
                f'"module": "{self.module_name}", "function": "%(funcName)s", '
                '"line": %(lineno)d, "message": "%(message)s"}'
            )
        else:
            formatter = logging.Formatter(
                '%(asctime)s | %(levelname)s | %(name)s | %(message)s'
            )

        # 创建处理器
        log_dir = Path(self.config.get("log_storage", {}).get("base_dir", "logs"))
        log_dir.mkdir(parents=True, exist_ok=True)

        file_handler = logging.FileHandler(log_dir / f"{self.module_name}.log")
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)

        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(formatter)
        self.logger.addHandler(console_handler)

    def _log(self, level: str, message: str, extra: Optional[Dict[str, Any]] = None):
        """内部日志记录方法"""
        extra = extra or {}

        if HAS_LOGURU:
            log_method = getattr(self.logger, level.lower(), self.logger.info)
            log_method(message, **extra)
        else:
            log_method = getattr(self.logger, level.lower(), self.logger.info)
            if extra:
                message = f"{message} | {json.dumps(extra, ensure_ascii=False)}"
            log_method(message)

    def debug(self, message: str, extra: Optional[Dict[str, Any]] = None):
        """记录调试日志"""
        self._log("DEBUG", message, extra)

    def info(self, message: str, extra: Optional[Dict[str, Any]] = None):
        """记录信息日志"""
        self._log("INFO", message, extra)

    def warning(self, message: str, extra: Optional[Dict[str, Any]] = None):
        """记录警告日志"""
        self._log("WARNING", message, extra)

    def error(self, message: str, extra: Optional[Dict[str, Any]] = None, exc_info: bool = False):
        """记录错误日志"""
        if exc_info:
            extra = extra or {}
            extra["exception"] = str(sys.exc_info()[1])
        self._log("ERROR", message, extra)

    def critical(self, message: str, extra: Optional[Dict[str, Any]] = None):
        """记录严重错误日志"""
        self._log("CRITICAL", message, extra)

    def log_operation(self, operation: str, duration: float,
                     success: bool, metadata: Optional[Dict[str, Any]] = None):
        """
        记录操作日志

        Args:
            operation: 操作名称
            duration: 持续时间(秒)
            success: 是否成功
            metadata: 额外元数据
        """
        extra = {
            "operation": operation,
            "duration": duration,
            "success": success,
            "timestamp": datetime.now().isoformat()
        }
        if metadata:
            extra.update(metadata)

        level = "INFO" if success else "ERROR"
        self._log(level, f"Operation {operation} completed", extra)


# 全局日志器缓存
_logger_cache = {}
_cache_lock = threading.Lock()


def get_logger(module_name: str, config_path: Optional[str] = None) -> MultimodalLogger:
    """
    获取或创建模块日志器

    Args:
        module_name: 模块名称
        config_path: 配置文件路径

    Returns:
        MultimodalLogger实例
    """
    cache_key = f"{module_name}:{config_path or 'default'}"

    with _cache_lock:
        if cache_key not in _logger_cache:
            _logger_cache[cache_key] = MultimodalLogger(module_name, config_path)

        return _logger_cache[cache_key]


# 示例使用
if __name__ == "__main__":
    # 获取日志器
    logger = get_logger("example_module")

    # 记录各种级别日志
    logger.debug("This is a debug message", {"key": "value"})
    logger.info("Application started", {"version": "1.0.0"})
    logger.warning("Low memory warning", {"usage": 85})
    logger.error("Database connection failed", {"error_code": "DB001"})

    # 记录操作
    logger.log_operation("data_processing", 2.5, True, {"records": 1000})
