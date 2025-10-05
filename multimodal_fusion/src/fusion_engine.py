# 多模态融合引擎
"""
MultimodalMind 多模态融合引擎核心实现

提供完整的多模态融合功能：
- 多模态输入处理
- 编码器管理
- 融合策略选择
- 推理和输出
"""

import torch
import torch.nn as nn
from typing import Any, Dict, List, Optional, Union, Tuple
from dataclasses import dataclass
from enum import Enum
import logging

from core.src.config_manager import ConfigManager
from core.src.exceptions import ProcessingError


class FusionStrategy(Enum):
    """融合策略枚举"""
    EARLY = "early"           # 早期融合
    LATE = "late"            # 晚期融合
    ATTENTION = "attention"   # 注意力融合
    DYNAMIC = "dynamic"       # 动态融合


@dataclass
class FusionConfig:
    """融合配置"""
    # 模型配置
    text_encoder_name: str = "bert-base-chinese"
    image_encoder_name: str = "vit-base-patch16-224"
    video_encoder_name: str = "timesformer"

    # 融合配置
    fusion_strategy: FusionStrategy = FusionStrategy.ATTENTION
    fusion_dim: int = 768
    num_heads: int = 12
    num_layers: int = 6
    dropout: float = 0.1

    # 设备配置
    device: str = "auto"  # auto/cuda/cpu

    # 缓存配置
    use_cache: bool = True
    cache_ttl: float = 3600.0

    # 性能配置
    max_batch_size: int = 32
    fp16_inference: bool = False

    def __post_init__(self):
        """后初始化处理"""
        if isinstance(self.fusion_strategy, str):
            self.fusion_strategy = FusionStrategy(self.fusion_strategy)


class MultimodalFusionEngine:
    """多模态融合引擎"""

    def __init__(self, config: Optional[FusionConfig] = None,
                 config_path: Optional[str] = None):
        """
        初始化融合引擎

        Args:
            config: 融合配置
            config_path: 配置文件路径
        """
        self.logger = logging.getLogger("multimodal_fusion")

        # 加载配置
        if config:
            self.config = config
        elif config_path:
            config_manager = ConfigManager()
            config_dict = config_manager.load_config(config_path)
            self.config = FusionConfig(**config_dict)
        else:
            self.config = FusionConfig()

        # 初始化组件
        self.device = self._get_device()
        self.encoders = {}
        self.fusion_model = None
        self.cache_manager = None

        # 初始化状态
        self.is_initialized = False

        self.logger.info("MultimodalFusionEngine initialized")

    def _get_device(self) -> torch.device:
        """获取计算设备"""
        if self.config.device == "auto":
            return torch.device("cuda" if torch.cuda.is_available() else "cpu")
        else:
            return torch.device(self.config.device)

    def initialize(self) -> bool:
        """
        初始化引擎

        Returns:
            是否成功
        """
        try:
            self.logger.info("Initializing multimodal fusion engine...")

            # 初始化编码器
            self._init_encoders()

            # 初始化融合模型
            self._init_fusion_model()

            # 初始化缓存
            if self.config.use_cache:
                self._init_cache()

            self.is_initialized = True
            self.logger.info("Multimodal fusion engine initialized successfully")
            return True

        except Exception as e:
            self.logger.error(f"Failed to initialize fusion engine: {e}")
            return False

    def _init_encoders(self):
        """初始化编码器"""
        from .encoders import TextEncoder, ImageEncoder, VideoEncoder

        self.logger.info("Initializing encoders...")

        # 文本编码器
        self.encoders['text'] = TextEncoder(
            model_name=self.config.text_encoder_name,
            device=self.device
        )

        # 图像编码器
        self.encoders['image'] = ImageEncoder(
            model_name=self.config.image_encoder_name,
            device=self.device
        )

        # 视频编码器
        self.encoders['video'] = VideoEncoder(
            model_name=self.config.video_encoder_name,
            device=self.device
        )

        self.logger.info("Encoders initialized")

    def _init_fusion_model(self):
        """初始化融合模型"""
        from .fusion_strategies import AttentionFusion, EarlyFusion, DynamicFusion

        self.logger.info(f"Initializing fusion model with strategy: {self.config.fusion_strategy.value}")

        if self.config.fusion_strategy == FusionStrategy.ATTENTION:
            self.fusion_model = AttentionFusion(
                input_dim=self.config.fusion_dim,
                num_heads=self.config.num_heads,
                num_layers=self.config.num_layers,
                dropout=self.config.dropout
            )
        elif self.config.fusion_strategy == FusionStrategy.EARLY:
            self.fusion_model = EarlyFusion(
                input_dim=self.config.fusion_dim,
                output_dim=self.config.fusion_dim
            )
        elif self.config.fusion_strategy == FusionStrategy.DYNAMIC:
            self.fusion_model = DynamicFusion(
                input_dim=self.config.fusion_dim,
                num_heads=self.config.num_heads
            )

        # 移动到设备
        self.fusion_model = self.fusion_model.to(self.device)

        # 启用半精度推理
        if self.config.fp16_inference and self.device.type == "cuda":
            self.fusion_model = self.fusion_model.half()

        self.logger.info("Fusion model initialized")

    def _init_cache(self):
        """初始化缓存"""
        from core.src.cache_manager import get_cache_manager

        self.cache_manager = get_cache_manager(
            backend="memory",
            config={"max_size": 1000}
        )
        self.logger.info("Cache initialized")

    def fuse(self, inputs: Dict[str, Any],
             use_cache: bool = True) -> Dict[str, Any]:
        """
        执行多模态融合

        Args:
            inputs: 多模态输入字典
                {
                    "text": "文本内容" 或 tensor,
                    "image": PIL.Image 或 tensor,
                    "video": video_frames 或 tensor
                }
            use_cache: 是否使用缓存

        Returns:
            融合结果字典
        """
        if not self.is_initialized:
            raise RuntimeError("Fusion engine not initialized")

        try:
            # 生成缓存键
            cache_key = None
            if use_cache and self.cache_manager:
                cache_key = self._generate_cache_key(inputs)

                # 尝试从缓存获取
                cached_result = self.cache_manager.get(cache_key)
                if cached_result:
                    self.logger.debug("Fusion result from cache")
                    return cached_result

            self.logger.debug("Starting multimodal fusion")

            # 编码各模态
            encoded_features = self._encode_inputs(inputs)

            # 执行融合
            fused_output = self._perform_fusion(encoded_features)

            # 构建结果
            result = {
                "fused_features": fused_output,
                "modalities_used": list(encoded_features.keys()),
                "fusion_strategy": self.config.fusion_strategy.value,
                "timestamp": torch.cuda.Event().elapsed_time(torch.cuda.Event()) if self.device.type == "cuda" else 0
            }

            # 缓存结果
            if cache_key and self.cache_manager:
                self.cache_manager.set(cache_key, result, ttl=self.config.cache_ttl)

            self.logger.debug("Multimodal fusion completed")
            return result

        except Exception as e:
            self.logger.error(f"Fusion failed: {e}")
            raise ProcessingError("fusion", inputs, f"Fusion failed: {e}", cause=e)

    def _generate_cache_key(self, inputs: Dict[str, Any]) -> str:
        """生成缓存键"""
        import hashlib
        import json

        # 简化输入用于生成缓存键
        key_data = {}
        for modality, data in inputs.items():
            if modality == "text" and isinstance(data, str):
                key_data[modality] = hashlib.md5(data.encode()).hexdigest()[:8]
            elif hasattr(data, 'shape'):
                key_data[modality] = f"tensor_{data.shape}"
            else:
                key_data[modality] = str(type(data))

        key_str = json.dumps(key_data, sort_keys=True)
        return hashlib.md5(key_str.encode()).hexdigest()

    def _encode_inputs(self, inputs: Dict[str, Any]) -> Dict[str, torch.Tensor]:
        """
        编码多模态输入

        Args:
            inputs: 原始输入

        Returns:
            编码后的特征字典
        """
        encoded_features = {}

        for modality, data in inputs.items():
            if modality in self.encoders:
                encoder = self.encoders[modality]
                encoded_features[modality] = encoder.encode(data)
                self.logger.debug(f"Encoded {modality}: {encoded_features[modality].shape}")
            else:
                self.logger.warning(f"Unknown modality: {modality}")

        if not encoded_features:
            raise ProcessingError("encoding", inputs, "No valid modalities found")

        return encoded_features

    def _perform_fusion(self, features: Dict[str, torch.Tensor]) -> torch.Tensor:
        """
        执行融合操作

        Args:
            features: 各模态特征

        Returns:
            融合后的特征
        """
        with torch.no_grad():
            if self.config.fp16_inference and self.device.type == "cuda":
                with torch.cuda.amp.autocast():
                    return self.fusion_model(features)
            else:
                return self.fusion_model(features)

    def encode_text(self, text: Union[str, List[str]]) -> torch.Tensor:
        """
        单独编码文本

        Args:
            text: 文本输入

        Returns:
            文本特征
        """
        if not self.is_initialized:
            raise RuntimeError("Fusion engine not initialized")

        return self.encoders['text'].encode(text)

    def encode_image(self, image: Any) -> torch.Tensor:
        """
        单独编码图像

        Args:
            image: 图像输入

        Returns:
            图像特征
        """
        if not self.is_initialized:
            raise RuntimeError("Fusion engine not initialized")

        return self.encoders['image'].encode(image)

    def encode_video(self, video: Any) -> torch.Tensor:
        """
        单独编码视频

        Args:
            video: 视频输入

        Returns:
            视频特征
        """
        if not self.is_initialized:
            raise RuntimeError("Fusion engine not initialized")

        return self.encoders['video'].encode(video)

    def get_status(self) -> Dict[str, Any]:
        """
        获取引擎状态

        Returns:
            状态信息
        """
        return {
            "initialized": self.is_initialized,
            "device": str(self.device),
            "fusion_strategy": self.config.fusion_strategy.value,
            "encoders": {
                modality: encoder.get_status()
                for modality, encoder in self.encoders.items()
            },
            "cache_enabled": self.cache_manager is not None,
            "fp16_enabled": self.config.fp16_inference
        }

    def clear_cache(self) -> bool:
        """
        清空缓存

        Returns:
            是否成功
        """
        if self.cache_manager:
            return self.cache_manager.clear()
        return True

    def get_cache_stats(self) -> Dict[str, Any]:
        """
        获取缓存统计信息

        Returns:
            缓存统计
        """
        if self.cache_manager:
            return self.cache_manager.get_stats()
        return {}


# 便捷函数
def create_fusion_engine(config_path: Optional[str] = None) -> MultimodalFusionEngine:
    """
    创建融合引擎

    Args:
        config_path: 配置文件路径

    Returns:
        融合引擎实例
    """
    engine = MultimodalFusionEngine(config_path=config_path)
    if not engine.initialize():
        raise RuntimeError("Failed to initialize fusion engine")
    return engine



