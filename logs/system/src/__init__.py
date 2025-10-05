# 日志系统初始化文件
"""
MultimodalMind System Logging System

提供完整的日志解决方案：
- 结构化日志记录
- 多级别日志管理
- 分布式日志聚合
- 实时监控和告警
- 日志分析和可视化
"""

__version__ = "0.1.0"
__author__ = "MultimodalMind Team"

from .multimodal_logger import MultimodalLogger, get_logger

# 条件导入（避免依赖缺失导致导入失败）
try:
    from .log_analyzer import LogAnalyzer
    _LOG_ANALYZER_AVAILABLE = True
except ImportError:
    _LOG_ANALYZER_AVAILABLE = False
    LogAnalyzer = None

try:
    from .log_config import LogConfig
    _LOG_CONFIG_AVAILABLE = True
except ImportError:
    _LOG_CONFIG_AVAILABLE = False
    LogConfig = None

__all__ = [
    'MultimodalLogger',
    'get_logger',
]

if _LOG_ANALYZER_AVAILABLE:
    __all__.append('LogAnalyzer')
if _LOG_CONFIG_AVAILABLE:
    __all__.append('LogConfig')
