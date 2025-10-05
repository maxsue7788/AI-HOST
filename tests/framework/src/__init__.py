# 测试框架初始化文件
"""
MultimodalMind Unified Testing Framework

提供完整的测试生命周期管理，包括：
- 单元测试和集成测试
- 性能测试和基准测试
- 测试报告生成和分析
- CI/CD集成支持
"""

__version__ = "0.1.0"
__author__ = "MultimodalMind Team"

from .test_runner import TestRunner
from .test_config import TestConfig
from .report_generator import ReportGenerator

__all__ = [
    'TestRunner',
    'TestConfig',
    'ReportGenerator'
]



