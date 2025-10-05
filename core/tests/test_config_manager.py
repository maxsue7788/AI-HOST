# 配置管理器测试
"""
测试配置管理器的各项功能：
- 配置文件加载
- 配置验证
- 环境变量覆盖
- 配置热重载
"""

import unittest
import tempfile
import os
import yaml
from pathlib import Path
from unittest.mock import patch, mock_open

from core.src.config_manager import ConfigManager, ConfigError, ConfigValidator


class TestConfigManager(unittest.TestCase):
    """配置管理器测试类"""

    def setUp(self):
        """测试前准备"""
        self.temp_dir = tempfile.mkdtemp()
        self.config_path = Path(self.temp_dir) / "test_config.yaml"

        # 创建测试配置文件
        self.test_config = {
            "system": {
                "name": "TestSystem",
                "version": "1.0.0",
                "debug": False
            },
            "database": {
                "host": "localhost",
                "port": 5432,
                "name": "test_db"
            }
        }

        with open(self.config_path, 'w') as f:
            yaml.dump(self.test_config, f)

    def tearDown(self):
        """测试后清理"""
        # 清理临时文件
        if self.config_path.exists():
            self.config_path.unlink()
        os.rmdir(self.temp_dir)

    def test_load_config_file(self):
        """测试配置文件加载"""
        manager = ConfigManager()
        config = manager.load_config(str(self.config_path))

        self.assertEqual(config["system"]["name"], "TestSystem")
        self.assertEqual(config["database"]["port"], 5432)

    def test_config_validation(self):
        """测试配置验证"""
        # 创建验证器
        schema = {
            "system.name": {"type": "str", "required": True},
            "database.port": {"type": "int", "min": 1000, "max": 9999}
        }
        validator = ConfigValidator(schema)
        manager = ConfigManager()
        manager.add_validator("test", validator)

        # 有效配置应该通过
        valid_config = {
            "system": {"name": "Test"},
            "database": {"port": 5432}
        }
        self.assertTrue(validator.validate(valid_config))

        # 无效配置应该失败
        invalid_config = {
            "system": {"name": "Test"},
            "database": {"port": 99999}  # 超出最大值
        }
        with self.assertRaises(ConfigError):
            validator.validate(invalid_config)

    def test_environment_override(self):
        """测试环境变量覆盖"""
        # 设置环境变量
        os.environ["MULTIMODAL_SYSTEM_NAME"] = "OverrideName"
        os.environ["MULTIMODAL_DATABASE_PORT"] = "3306"

        try:
            manager = ConfigManager()
            config = manager.load_config(str(self.config_path))

            # 检查环境变量是否覆盖了配置
            self.assertEqual(config["system"]["name"], "OverrideName")
            self.assertEqual(config["database"]["port"], 3306)
        finally:
            # 清理环境变量
            del os.environ["MULTIMODAL_SYSTEM_NAME"]
            del os.environ["MULTIMODAL_DATABASE_PORT"]

    def test_get_method(self):
        """测试get方法"""
        manager = ConfigManager(str(self.config_path))

        # 测试获取存在的配置
        self.assertEqual(manager.get("system.name"), "TestSystem")
        self.assertEqual(manager.get("database.port"), 5432)

        # 测试获取不存在的配置
        self.assertIsNone(manager.get("nonexistent.key"))
        self.assertEqual(manager.get("nonexistent.key", "default"), "default")

    def test_set_method(self):
        """测试set方法"""
        manager = ConfigManager(str(self.config_path))

        # 设置新值
        manager.set("new_key", "new_value")
        self.assertEqual(manager.get("new_key"), "new_value")

        # 修改现有值
        manager.set("system.name", "ModifiedName")
        self.assertEqual(manager.get("system.name"), "ModifiedName")

    def test_config_file_not_found(self):
        """测试配置文件不存在的情况"""
        manager = ConfigManager()
        with self.assertRaises(ConfigError):
            manager.load_config("nonexistent_file.yaml")

    def test_unsupported_format(self):
        """测试不支持的文件格式"""
        invalid_path = Path(self.temp_dir) / "test.invalid"
        invalid_path.write_text("invalid content")

        manager = ConfigManager()
        with self.assertRaises(ConfigError):
            manager.load_config(str(invalid_path))

    @patch('builtins.open', new_callable=mock_open, read_data="invalid: yaml: content:")
    def test_invalid_yaml(self, mock_file):
        """测试无效的YAML配置"""
        manager = ConfigManager()
        with self.assertRaises(ConfigError):
            manager.load_config("dummy.yaml")

    def test_config_info(self):
        """测试配置信息获取"""
        manager = ConfigManager(str(self.config_path))
        info = manager.get_config_info()

        self.assertIn("cache_size", info)
        self.assertIn("validators", info)
        self.assertIn("metadata", info)


class TestConfigValidator(unittest.TestCase):
    """配置验证器测试类"""

    def test_validation_schema(self):
        """测试验证模式"""
        schema = {
            "name": {"type": "str", "required": True},
            "age": {"type": "int", "min": 0, "max": 150},
            "email": {"type": "str", "required": False}
        }
        validator = ConfigValidator(schema)

        # 有效配置
        valid_config = {
            "name": "John Doe",
            "age": 30,
            "email": "john@example.com"
        }
        self.assertTrue(validator.validate(valid_config))

        # 缺失必需字段
        invalid_config1 = {"age": 30}
        with self.assertRaises(ConfigError):
            validator.validate(invalid_config1)

        # 类型不匹配
        invalid_config2 = {
            "name": "John",
            "age": "thirty"  # 应该是int
        }
        with self.assertRaises(ConfigError):
            validator.validate(invalid_config2)

        # 超出范围
        invalid_config3 = {
            "name": "John",
            "age": 200  # 超出最大值
        }
        with self.assertRaises(ConfigError):
            validator.validate(invalid_config3)

    def test_enum_validation(self):
        """测试枚举验证"""
        schema = {
            "status": {"enum": ["active", "inactive", "pending"]}
        }
        validator = ConfigValidator(schema)

        # 有效枚举值
        self.assertTrue(validator.validate({"status": "active"}))

        # 无效枚举值
        with self.assertRaises(ConfigError):
            validator.validate({"status": "unknown"})


if __name__ == '__main__':
    unittest.main()



