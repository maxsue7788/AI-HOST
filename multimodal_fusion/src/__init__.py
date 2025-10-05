# 多模态融合引擎初始化文件
"""
MultimodalMind 多模态融合引擎

提供多模态数据融合的核心功能：
- 多模态编码器 (文本/图像/视频)
- 融合策略 (注意力融合/早期融合/动态融合)
- 推理接口
- 配置管理
"""

__version__ = "0.1.0"
__author__ = "MultimodalMind Team"

from .fusion_engine import MultimodalFusionEngine, FusionConfig
from .encoders import TextEncoder, ImageEncoder, VideoEncoder
from .fusion_strategies import AttentionFusion, EarlyFusion, DynamicFusion

__all__ = [
    'MultimodalFusionEngine',
    'FusionConfig',
    'TextEncoder',
    'ImageEncoder',
    'VideoEncoder',
    'AttentionFusion',
    'EarlyFusion',
    'DynamicFusion'
]



