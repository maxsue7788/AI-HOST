# 核心模块初始化文件
"""
MultimodalMind Core Utilities

提供所有模块共享的基础设施：
- 配置管理
- 日志系统
- 监控工具
- 异常处理
- 缓存管理
- 事件总线
"""

__version__ = "0.1.0"
__author__ = "MultimodalMind Team"

from .config_manager import ConfigManager
from .exceptions import MultimodalError, ModuleError, ValidationError
from .event_bus import EventBus

# 条件导入（避免依赖缺失导致导入失败）
try:
    from .monitor import SystemMonitor
    _SYSTEM_MONITOR_AVAILABLE = True
except ImportError:
    _SYSTEM_MONITOR_AVAILABLE = False
    SystemMonitor = None

try:
    from .cache_manager import CacheManager
    _CACHE_MANAGER_AVAILABLE = True
except ImportError:
    _CACHE_MANAGER_AVAILABLE = False
    CacheManager = None

try:
    from .module_registry import ModuleRegistry
    _MODULE_REGISTRY_AVAILABLE = True
except ImportError:
    _MODULE_REGISTRY_AVAILABLE = False
    ModuleRegistry = None

__all__ = [
    'ConfigManager',
    'MultimodalError',
    'ModuleError',
    'ValidationError',
    'EventBus',
]

if _SYSTEM_MONITOR_AVAILABLE:
    __all__.append('SystemMonitor')
if _CACHE_MANAGER_AVAILABLE:
    __all__.append('CacheManager')
if _MODULE_REGISTRY_AVAILABLE:
    __all__.append('ModuleRegistry')
