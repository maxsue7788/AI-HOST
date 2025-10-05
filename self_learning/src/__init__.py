# AI自我学习代理初始化文件
"""
MultimodalMind AI自我学习代理

提供智能学习和适应能力：
- 经验回放和优先级采样
- 在线学习和离线重放
- 主动学习策略
- 知识保留和遗忘预防
- 持续模型优化
"""

__version__ = "0.1.0"
__author__ = "MultimodalMind Team"

from .learning_agent import SelfLearningAgent, LearningConfig
from .experience_buffer import ExperienceBuffer, PrioritizedExperienceBuffer
from .learning_algorithms import OnlineLearner, OfflineReplayer
from .active_learning import ActiveLearner
from .forgetting_prevention import KnowledgeRetainer

__all__ = [
    'SelfLearningAgent',
    'LearningConfig',
    'ExperienceBuffer',
    'PrioritizedExperienceBuffer',
    'OnlineLearner',
    'OfflineReplayer',
    'ActiveLearner',
    'KnowledgeRetainer'
]



