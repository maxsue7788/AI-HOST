# 配置管理器
"""
MultimodalMind 配置管理系统

提供统一的配置加载、管理和验证功能：
- 支持YAML/JSON/TOML格式
- 环境变量覆盖
- 配置验证和类型检查
- 热重载支持
"""

import os
import json
import yaml
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
from dataclasses import dataclass
from abc import ABC, abstractmethod
import threading
import hashlib


class ConfigError(Exception):
    """配置相关异常"""
    pass


class ConfigValidator(ABC):
    """配置验证器基类"""

    @abstractmethod
    def validate(self, config: Dict[str, Any]) -> bool:
        """验证配置"""
        pass

    @abstractmethod
    def get_schema(self) -> Dict[str, Any]:
        """获取配置模式"""
        pass


class BaseConfigValidator(ConfigValidator):
    """基础配置验证器"""

    def __init__(self, schema: Dict[str, Any]):
        self.schema = schema

    def validate(self, config: Dict[str, Any]) -> bool:
        """基础验证逻辑"""
        return self._validate_recursive(config, self.schema)

    def _validate_recursive(self, config: Dict[str, Any], schema: Dict[str, Any]) -> bool:
        """递归验证配置"""
        for key, rule in schema.items():
            if key not in config and rule.get('required', False):
                raise ConfigError(f"Missing required config key: {key}")

            if key in config:
                value = config[key]
                expected_type = rule.get('type')

                # 类型检查
                if expected_type and not isinstance(value, self._get_type_class(expected_type)):
                    raise ConfigError(f"Config key '{key}' type mismatch. Expected {expected_type}, got {type(value)}")

                # 范围检查
                if 'min' in rule and isinstance(value, (int, float)) and value < rule['min']:
                    raise ConfigError(f"Config key '{key}' value {value} below minimum {rule['min']}")

                if 'max' in rule and isinstance(value, (int, float)) and value > rule['max']:
                    raise ConfigError(f"Config key '{key}' value {value} above maximum {rule['max']}")

                # 枚举检查
                if 'enum' in rule and value not in rule['enum']:
                    raise ConfigError(f"Config key '{key}' value {value} not in allowed values {rule['enum']}")

                # 递归验证嵌套配置
                if 'properties' in rule and isinstance(value, dict):
                    if not self._validate_recursive(value, rule['properties']):
                        return False

        return True

    def _get_type_class(self, type_name: str):
        """获取类型对应的类"""
        type_map = {
            'str': str,
            'int': int,
            'float': float,
            'bool': bool,
            'list': list,
            'dict': dict
        }
        return type_map.get(type_name, object)

    def get_schema(self) -> Dict[str, Any]:
        """获取配置模式"""
        return self.schema


@dataclass
class ConfigMetadata:
    """配置元数据"""
    path: str
    format: str
    last_modified: float
    checksum: str
    version: str = "1.0"


class ConfigManager:
    """配置管理器主类"""

    def __init__(self, config_path: Optional[str] = None, auto_reload: bool = False):
        """
        初始化配置管理器

        Args:
            config_path: 配置文件路径
            auto_reload: 是否启用自动重载
        """
        self.config_path = config_path
        self.auto_reload = auto_reload
        self._config_cache: Dict[str, Any] = {}
        self._metadata_cache: Dict[str, ConfigMetadata] = {}
        self._validators: Dict[str, ConfigValidator] = {}
        self._lock = threading.RLock()

        # 支持的文件格式
        self._loaders = {
            '.yaml': self._load_yaml,
            '.yml': self._load_yaml,
            '.json': self._load_json,
            '.toml': self._load_toml
        }

        # 环境变量前缀
        self.env_prefix = "MULTIMODAL_"

        # 初始化默认配置
        self._init_default_config()

    def _init_default_config(self):
        """初始化默认配置"""
        self._config_cache['system'] = {
            'name': 'MultimodalMind',
            'version': '0.1.0',
            'environment': os.getenv('MULTIMODAL_ENV', 'development'),
            'debug': os.getenv('MULTIMODAL_DEBUG', 'false').lower() == 'true'
        }

    def load_config(self, config_path: str, validate: bool = True) -> Dict[str, Any]:
        """
        加载配置文件

        Args:
            config_path: 配置文件路径
            validate: 是否验证配置

        Returns:
            配置字典
        """
        config_path = Path(config_path)
        if not config_path.exists():
            raise ConfigError(f"Config file not found: {config_path}")

        # 检查文件是否已修改
        current_modified = config_path.stat().st_mtime
        cache_key = str(config_path)

        if cache_key in self._metadata_cache:
            metadata = self._metadata_cache[cache_key]
            if metadata.last_modified == current_modified:
                return self._config_cache.get(cache_key, {})

        # 加载配置
        config = self._load_config_file(config_path)

        # 环境变量覆盖
        config = self._apply_env_overrides(config)

        # 验证配置
        if validate:
            validator_key = config_path.stem
            if validator_key in self._validators:
                if not self._validators[validator_key].validate(config):
                    raise ConfigError(f"Config validation failed for {config_path}")

        # 更新缓存
        with self._lock:
            self._config_cache[cache_key] = config
            self._metadata_cache[cache_key] = ConfigMetadata(
                path=str(config_path),
                format=config_path.suffix,
                last_modified=current_modified,
                checksum=self._calculate_checksum(config),
                version=config.get('version', '1.0')
            )

        return config

    def _load_config_file(self, config_path: Path) -> Dict[str, Any]:
        """加载配置文件"""
        suffix = config_path.suffix.lower()
        if suffix not in self._loaders:
            raise ConfigError(f"Unsupported config format: {suffix}")

        return self._loaders[suffix](config_path)

    def _load_yaml(self, path: Path) -> Dict[str, Any]:
        """加载YAML文件"""
        try:
            import yaml
            with open(path, 'r', encoding='utf-8') as f:
                return yaml.safe_load(f) or {}
        except ImportError:
            raise ConfigError("PyYAML is required for YAML config files")
        except Exception as e:
            raise ConfigError(f"Failed to load YAML config: {e}")

    def _load_json(self, path: Path) -> Dict[str, Any]:
        """加载JSON文件"""
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception as e:
            raise ConfigError(f"Failed to load JSON config: {e}")

    def _load_toml(self, path: Path) -> Dict[str, Any]:
        """加载TOML文件"""
        try:
            import tomllib  # Python 3.11+
            with open(path, 'rb') as f:
                return tomllib.load(f)
        except ImportError:
            try:
                import tomli  # Python < 3.11
                with open(path, 'rb') as f:
                    return tomli.load(f)
            except ImportError:
                raise ConfigError("tomli or tomllib is required for TOML config files")
        except Exception as e:
            raise ConfigError(f"Failed to load TOML config: {e}")

    def _apply_env_overrides(self, config: Dict[str, Any]) -> Dict[str, Any]:
        """应用环境变量覆盖"""
        def override_recursive(config_dict: Dict[str, Any], prefix: str = "") -> Dict[str, Any]:
            result = {}
            for key, value in config_dict.items():
                env_key = f"{self.env_prefix}{prefix}{key}".upper().replace('.', '_')

                # 检查环境变量
                if env_key in os.environ:
                    env_value = os.environ[env_key]

                    # 类型转换
                    if isinstance(value, bool):
                        result[key] = env_value.lower() in ('true', '1', 'yes', 'on')
                    elif isinstance(value, int):
                        result[key] = int(env_value)
                    elif isinstance(value, float):
                        result[key] = float(env_value)
                    else:
                        result[key] = env_value
                elif isinstance(value, dict):
                    result[key] = override_recursive(value, f"{prefix}{key}.")
                else:
                    result[key] = value

            return result

        return override_recursive(config)

    def _calculate_checksum(self, config: Dict[str, Any]) -> str:
        """计算配置校验和"""
        config_str = json.dumps(config, sort_keys=True, default=str)
        return hashlib.md5(config_str.encode()).hexdigest()

    def get(self, key: str, default: Any = None) -> Any:
        """
        获取配置值

        Args:
            key: 配置键 (支持点分隔，如 'system.version')
            default: 默认值

        Returns:
            配置值
        """
        keys = key.split('.')
        value = self._config_cache.get('system', {})

        for k in keys:
            if isinstance(value, dict):
                value = value.get(k, default)
            else:
                return default

        return value

    def set(self, key: str, value: Any) -> None:
        """
        设置配置值

        Args:
            key: 配置键
            value: 配置值
        """
        keys = key.split('.')
        config = self._config_cache.get('system', {})

        # 导航到正确的嵌套位置
        for k in keys[:-1]:
            if k not in config:
                config[k] = {}
            config = config[k]

        config[keys[-1]] = value

    def get_module_config(self, module_name: str) -> Dict[str, Any]:
        """
        获取模块配置

        Args:
            module_name: 模块名称

        Returns:
            模块配置字典
        """
        cache_key = f"module_{module_name}"
        if cache_key in self._config_cache:
            return self._config_cache[cache_key]

        # 尝试加载模块配置
        config_paths = [
            f"{module_name}/config/{module_name}_config.yaml",
            f"{module_name}/config/{module_name}_config.yml",
            f"{module_name}/config/{module_name}_config.json"
        ]

        for config_path in config_paths:
            if Path(config_path).exists():
                try:
                    config = self.load_config(config_path)
                    self._config_cache[cache_key] = config
                    return config
                except Exception as e:
                    print(f"Warning: Failed to load config for {module_name}: {e}")

        return {}

    def add_validator(self, name: str, validator: ConfigValidator) -> None:
        """
        添加配置验证器

        Args:
            name: 验证器名称
            validator: 验证器实例
        """
        self._validators[name] = validator

    def reload_all(self) -> None:
        """重新加载所有配置"""
        with self._lock:
            self._config_cache.clear()
            self._metadata_cache.clear()

    def get_config_info(self) -> Dict[str, Any]:
        """获取配置信息"""
        return {
            'cache_size': len(self._config_cache),
            'validators': list(self._validators.keys()),
            'metadata': {
                k: {
                    'path': v.path,
                    'format': v.format,
                    'last_modified': v.last_modified,
                    'version': v.version
                }
                for k, v in self._metadata_cache.items()
            }
        }


# 全局配置管理器实例
_config_manager = None
_config_lock = threading.Lock()


def get_config_manager(config_path: Optional[str] = None) -> ConfigManager:
    """
    获取全局配置管理器实例

    Args:
        config_path: 配置文件路径

    Returns:
        ConfigManager实例
    """
    global _config_manager

    if _config_manager is None:
        with _config_lock:
            if _config_manager is None:
                _config_manager = ConfigManager(config_path)

    return _config_manager



