# 知识蒸馏引擎初始化文件
"""
MultimodalMind 知识蒸馏引擎 - 简化版

提供简单易用的模型压缩能力：
- 一键知识蒸馏
- 自动负载平衡
- 即插即用设计
"""

__version__ = "0.2.0"
__author__ = "MultimodalMind Team"

from .distillation_engine import (
    SimpleKnowledgeDistiller,
    KnowledgeDistillationEngine,  # 向后兼容别名
    create_simple_distiller,
    create_distillation_engine
)

__all__ = [
    'SimpleKnowledgeDistiller',
    'KnowledgeDistillationEngine',  # 向后兼容
    'create_simple_distiller',
    'create_distillation_engine'
]
