# 自我决策引擎初始化文件
"""
MultimodalMind 自我决策引擎

提供智能决策制定能力：
- 多准则决策算法
- 风险评估和伦理约束
- 决策监控和反馈
"""

__version__ = "0.1.0"
__author__ = "MultimodalMind Team"

from .decision_engine import SelfDecisionEngine, DecisionConfig

__all__ = [
    'SelfDecisionEngine',
    'DecisionConfig'
]



