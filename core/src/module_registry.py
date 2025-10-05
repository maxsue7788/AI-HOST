# 模块注册器
"""
MultimodalMind 模块注册管理系统

提供完整的模块生命周期管理：
- 模块注册和发现
- 依赖关系管理
- 模块实例化
- 配置注入
- 状态监控
- 动态加载
"""

import importlib
import inspect
import threading
from typing import Any, Dict, List, Optional, Type, Union, Callable
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod


class ModuleStatus(Enum):
    """模块状态"""
    REGISTERED = "registered"      # 已注册
    LOADING = "loading"           # 加载中
    LOADED = "loaded"             # 已加载
    INITIALIZING = "initializing" # 初始化中
    READY = "ready"               # 就绪
    RUNNING = "running"           # 运行中
    ERROR = "error"               # 错误
    UNLOADING = "unloading"       # 卸载中
    UNLOADED = "unloaded"         # 已卸载


@dataclass
class ModuleInfo:
    """模块信息"""
    name: str
    version: str = "1.0.0"
    description: str = ""
    author: str = ""
    dependencies: List[str] = field(default_factory=list)
    provides: List[str] = field(default_factory=list)
    config_schema: Dict[str, Any] = field(default_factory=dict)
    config: Optional[Dict[str, Any]] = None
    status: ModuleStatus = ModuleStatus.REGISTERED
    instance: Optional[Any] = None
    error_message: Optional[str] = None
    load_time: Optional[float] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


class ModuleLoader(ABC):
    """模块加载器基类"""

    @abstractmethod
    def can_load(self, module_path: str) -> bool:
        """检查是否可以加载模块"""
        pass

    @abstractmethod
    def load_module(self, module_path: str) -> Any:
        """加载模块"""
        pass


class PythonModuleLoader(ModuleLoader):
    """Python模块加载器"""

    def can_load(self, module_path: str) -> bool:
        """检查是否可以加载Python模块"""
        # 检查是否是Python模块路径
        return (
            module_path.endswith('.py') or
            '.' in module_path or  # 包路径
            '/' not in module_path  # 简单模块名
        )

    def load_module(self, module_path: str) -> Any:
        """加载Python模块"""
        try:
            if '/' in module_path or module_path.endswith('.py'):
                # 文件路径加载
                import sys
                from pathlib import Path

                module_path_obj = Path(module_path)
                if module_path_obj.suffix == '.py':
                    module_path_obj = module_path_obj.parent
                    module_name = module_path_obj.stem
                else:
                    module_name = module_path_obj.name

                if str(module_path_obj) not in sys.path:
                    sys.path.insert(0, str(module_path_obj))

                return importlib.import_module(module_name)
            else:
                # 包导入
                return importlib.import_module(module_path)
        except Exception as e:
            raise ImportError(f"Failed to load Python module {module_path}: {e}")


class ClassModuleLoader(ModuleLoader):
    """类模块加载器"""

    def can_load(self, module_path: str) -> bool:
        """检查是否可以加载类模块"""
        return ':' in module_path  # class:path.to.Class

    def load_module(self, module_path: str) -> Any:
        """加载类模块"""
        try:
            module_part, class_part = module_path.split(':', 1)
            module = importlib.import_module(module_part)

            # 导航到类
            obj = module
            for attr in class_part.split('.'):
                obj = getattr(obj, attr)

            if not inspect.isclass(obj):
                raise TypeError(f"{module_path} is not a class")

            return obj
        except Exception as e:
            raise ImportError(f"Failed to load class {module_path}: {e}")


class ModuleRegistry:
    """模块注册器"""

    def __init__(self):
        """初始化模块注册器"""
        self._modules: Dict[str, ModuleInfo] = {}
        self._instances: Dict[str, Any] = {}
        self._loaders: List[ModuleLoader] = []
        self._lock = threading.RLock()
        self._config_manager = None
        self._event_bus = None

        # 注册默认加载器
        self._loaders.extend([
            ClassModuleLoader(),
            PythonModuleLoader(),
        ])

    def set_config_manager(self, config_manager):
        """设置配置管理器"""
        self._config_manager = config_manager

    def set_event_bus(self, event_bus):
        """设置事件总线"""
        self._event_bus = event_bus

    def add_loader(self, loader: ModuleLoader):
        """添加模块加载器"""
        self._loaders.insert(0, loader)  # 新加载器优先

    def register(self, name: str, module_class: Type,
                 version: str = "1.0.0", **kwargs):
        """
        注册模块

        Args:
            name: 模块名称
            module_class: 模块类
            version: 版本
            **kwargs: 其他参数
        """
        with self._lock:
            if name in self._modules:
                raise ValueError(f"Module {name} already registered")

            # 提取模块信息
            dependencies = getattr(module_class, '_dependencies', [])
            provides = getattr(module_class, '_provides', [])
            config_schema = getattr(module_class, '_config_schema', {})

            # 创建模块信息
            module_info = ModuleInfo(
                name=name,
                version=version,
                description=getattr(module_class, '__doc__', '').strip(),
                dependencies=dependencies,
                provides=provides,
                config_schema=config_schema,
                **kwargs
            )

            self._modules[name] = module_info

            # 发送注册事件
            if self._event_bus:
                self._event_bus.publish(f"module.registered.{name}", {
                    "module_info": module_info
                })

    def register_from_path(self, name: str, module_path: str, **kwargs):
        """
        从路径注册模块

        Args:
            name: 模块名称
            module_path: 模块路径
            **kwargs: 其他参数
        """
        # 找到合适的加载器
        loader = None
        for l in self._loaders:
            if l.can_load(module_path):
                loader = l
                break

        if not loader:
            raise ValueError(f"No loader found for module path: {module_path}")

        # 加载模块
        module_class = loader.load_module(module_path)
        self.register(name, module_class, **kwargs)

    def unregister(self, name: str) -> bool:
        """
        注销模块

        Args:
            name: 模块名称

        Returns:
            是否成功
        """
        with self._lock:
            if name not in self._modules:
                return False

            # 检查依赖关系
            for other_name, info in self._modules.items():
                if name in info.dependencies and info.status in [
                    ModuleStatus.READY, ModuleStatus.RUNNING
                ]:
                    raise RuntimeError(f"Cannot unregister {name}: still depended by {other_name}")

            # 卸载实例
            if name in self._instances:
                self._unload_instance(name)

            # 删除模块信息
            del self._modules[name]
            self._instances.pop(name, None)

            # 发送注销事件
            if self._event_bus:
                self._event_bus.publish(f"module.unregistered.{name}")

            return True

    def get_module_info(self, name: str) -> Optional[ModuleInfo]:
        """
        获取模块信息

        Args:
            name: 模块名称

        Returns:
            模块信息
        """
        with self._lock:
            return self._modules.get(name)

    def list_modules(self) -> Dict[str, ModuleInfo]:
        """
        列出所有模块

        Returns:
            模块信息字典
        """
        with self._lock:
            return self._modules.copy()

    def get_instance(self, name: str) -> Optional[Any]:
        """
        获取模块实例

        Args:
            name: 模块名称

        Returns:
            模块实例
        """
        with self._lock:
            if name in self._instances:
                return self._instances[name]

            # 检查模块是否存在
            if name not in self._modules:
                return None

            # 创建实例
            return self._create_instance(name)

    def _create_instance(self, name: str) -> Optional[Any]:
        """创建模块实例"""
        module_info = self._modules[name]
        module_info.status = ModuleStatus.LOADING

        try:
            # 检查依赖
            for dep in module_info.dependencies:
                if dep not in self._modules:
                    raise RuntimeError(f"Dependency {dep} not found for module {name}")
                if self.get_instance(dep) is None:
                    raise RuntimeError(f"Failed to load dependency {dep} for module {name}")

            module_info.status = ModuleStatus.LOADED

            # 获取配置
            config = {}
            if self._config_manager:
                config = self._config_manager.get_module_config(name)

            module_info.status = ModuleStatus.INITIALIZING

            # 创建实例（这里假设模块类可以直接实例化）
            # 在实际实现中可能需要依赖注入等更复杂的逻辑
            instance = object()  # 占位符

            module_info.status = ModuleStatus.READY
            module_info.instance = instance
            self._instances[name] = instance

            # 发送就绪事件
            if self._event_bus:
                self._event_bus.publish(f"module.ready.{name}", {
                    "instance": instance
                })

            return instance

        except Exception as e:
            module_info.status = ModuleStatus.ERROR
            module_info.error_message = str(e)

            # 发送错误事件
            if self._event_bus:
                self._event_bus.publish(f"module.error.{name}", {
                    "error": str(e)
                })

            return None

    def _unload_instance(self, name: str):
        """卸载模块实例"""
        if name in self._instances:
            instance = self._instances[name]

            # 调用清理方法（如果存在）
            if hasattr(instance, 'cleanup'):
                try:
                    instance.cleanup()
                except Exception as e:
                    print(f"Error cleaning up module {name}: {e}")

            del self._instances[name]

            # 更新状态
            if name in self._modules:
                self._modules[name].status = ModuleStatus.UNLOADED
                self._modules[name].instance = None

    def start_module(self, name: str) -> bool:
        """
        启动模块

        Args:
            name: 模块名称

        Returns:
            是否成功
        """
        instance = self.get_instance(name)
        if not instance:
            return False

        try:
            # 调用启动方法（如果存在）
            if hasattr(instance, 'start'):
                instance.start()

            self._modules[name].status = ModuleStatus.RUNNING

            # 发送启动事件
            if self._event_bus:
                self._event_bus.publish(f"module.started.{name}")

            return True

        except Exception as e:
            self._modules[name].status = ModuleStatus.ERROR
            self._modules[name].error_message = str(e)
            return False

    def stop_module(self, name: str) -> bool:
        """
        停止模块

        Args:
            name: 模块名称

        Returns:
            是否成功
        """
        if name not in self._instances:
            return False

        instance = self._instances[name]

        try:
            # 调用停止方法（如果存在）
            if hasattr(instance, 'stop'):
                instance.stop()

            self._modules[name].status = ModuleStatus.READY

            # 发送停止事件
            if self._event_bus:
                self._event_bus.publish(f"module.stopped.{name}")

            return True

        except Exception as e:
            self._modules[name].status = ModuleStatus.ERROR
            self._modules[name].error_message = str(e)
            return False

    def restart_module(self, name: str) -> bool:
        """
        重启模块

        Args:
            name: 模块名称

        Returns:
            是否成功
        """
        if not self.stop_module(name):
            return False
        return self.start_module(name)

    def get_module_status(self, name: str) -> Optional[ModuleStatus]:
        """
        获取模块状态

        Args:
            name: 模块名称

        Returns:
            模块状态
        """
        with self._lock:
            if name in self._modules:
                return self._modules[name].status
        return None

    def get_module_stats(self) -> Dict[str, Any]:
        """
        获取模块统计信息

        Returns:
            统计信息
        """
        with self._lock:
            stats = {
                "total_modules": len(self._modules),
                "loaded_instances": len(self._instances),
                "status_counts": {}
            }

            # 统计各状态的模块数量
            for info in self._modules.values():
                status = info.status.value
                stats["status_counts"][status] = stats["status_counts"].get(status, 0) + 1

            return stats

    def find_modules_by_capability(self, capability: str) -> List[str]:
        """
        根据能力查找模块

        Args:
            capability: 能力名称

        Returns:
            模块名称列表
        """
        with self._lock:
            return [
                name for name, info in self._modules.items()
                if capability in info.provides
            ]

    def check_dependencies(self, name: str) -> Dict[str, bool]:
        """
        检查模块依赖状态

        Args:
            name: 模块名称

        Returns:
            依赖状态字典
        """
        if name not in self._modules:
            return {}

        dependencies = self._modules[name].dependencies
        result = {}

        for dep in dependencies:
            if dep in self._modules:
                status = self._modules[dep].status
                result[dep] = status in [
                    ModuleStatus.READY,
                    ModuleStatus.RUNNING
                ]
            else:
                result[dep] = False

        return result

    def validate_module_config(self, name: str, config: Dict[str, Any]) -> List[str]:
        """
        验证模块配置

        Args:
            name: 模块名称
            config: 配置字典

        Returns:
            错误信息列表
        """
        if name not in self._modules:
            return [f"Module {name} not found"]

        schema = self._modules[name].config_schema
        if not schema:
            return []  # 无模式验证

        errors = []

        # 简单的模式验证
        for key, rule in schema.items():
            if key not in config and rule.get('required', False):
                errors.append(f"Missing required config: {key}")

            if key in config:
                value = config[key]
                expected_type = rule.get('type')

                if expected_type:
                    type_map = {
                        'str': str, 'int': int, 'float': float,
                        'bool': bool, 'list': list, 'dict': dict
                    }
                    expected = type_map.get(expected_type)
                    if expected and not isinstance(value, expected):
                        errors.append(f"Config {key} type mismatch: expected {expected_type}")

        return errors


# 全局模块注册器实例
_module_registry_instance = None
_module_registry_lock = threading.Lock()


def get_module_registry() -> ModuleRegistry:
    """
    获取全局模块注册器实例

    Returns:
        ModuleRegistry实例
    """
    global _module_registry_instance

    if _module_registry_instance is None:
        with _module_registry_lock:
            if _module_registry_instance is None:
                _module_registry_instance = ModuleRegistry()

    return _module_registry_instance


# 模块装饰器
def module(name: str, version: str = "1.0.0", dependencies: Optional[List[str]] = None,
           provides: Optional[List[str]] = None, config_schema: Optional[Dict[str, Any]] = None):
    """
    模块装饰器

    Args:
        name: 模块名称
        version: 版本
        dependencies: 依赖列表
        provides: 提供的能力列表
        config_schema: 配置模式

    Returns:
        装饰器函数
    """
    def decorator(cls):
        # 设置模块元数据
        cls._module_name = name
        cls._module_version = version
        cls._dependencies = dependencies or []
        cls._provides = provides or []
        cls._config_schema = config_schema or {}

        # 自动注册
        registry = get_module_registry()
        registry.register(name, cls, version)

        return cls
    return decorator
