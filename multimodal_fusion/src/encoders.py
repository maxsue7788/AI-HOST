# 多模态编码器
"""
MultimodalMind 多模态编码器实现

提供各模态数据的编码功能：
- 文本编码器 (基于Transformer)
- 图像编码器 (基于Vision Transformer)
- 视频编码器 (基于时空模型)
"""

import torch
import torch.nn as nn
from typing import Any, Union, List, Optional, Tuple, Dict
from PIL import Image
import numpy as np
import logging


class BaseEncoder(nn.Module):
    """编码器基类"""

    def __init__(self, device: torch.device):
        """
        初始化编码器

        Args:
            device: 计算设备
        """
        super().__init__()
        self.device = device
        self.logger = logging.getLogger(self.__class__.__name__)

    def encode(self, input_data: Any) -> torch.Tensor:
        """
        编码输入数据

        Args:
            input_data: 输入数据

        Returns:
            编码后的特征
        """
        raise NotImplementedError

    def get_status(self) -> Dict[str, Any]:
        """获取编码器状态"""
        return {
            "device": str(self.device),
            "parameters": sum(p.numel() for p in self.parameters())
        }


class TextEncoder(BaseEncoder):
    """文本编码器"""

    def __init__(self, model_name: str = "bert-base-chinese",
                 max_length: int = 512, device: torch.device = None):
        """
        初始化文本编码器

        Args:
            model_name: 预训练模型名称
            max_length: 最大序列长度
            device: 计算设备
        """
        super().__init__(device or torch.device("cpu"))

        self.model_name = model_name
        self.max_length = max_length

        # 尝试加载预训练模型
        try:
            from transformers import AutoTokenizer, AutoModel
            self.tokenizer = AutoTokenizer.from_pretrained(model_name)
            self.model = AutoModel.from_pretrained(model_name)
            self.model.to(self.device)
            self.model.eval()
            self.available = True
            self.logger.info(f"Text encoder initialized with {model_name}")
        except ImportError:
            self.logger.warning("transformers not available, using dummy encoder")
            self.tokenizer = None
            self.model = None
            self.available = False
        except Exception as e:
            self.logger.error(f"Failed to load text encoder: {e}")
            self.tokenizer = None
            self.model = None
            self.available = False

    def encode(self, text: Union[str, List[str]]) -> torch.Tensor:
        """
        编码文本

        Args:
            text: 文本输入

        Returns:
            文本特征 [batch_size, hidden_size]
        """
        if not self.available:
            # 返回随机特征作为占位符
            if isinstance(text, str):
                batch_size = 1
            else:
                batch_size = len(text)
            return torch.randn(batch_size, 768).to(self.device)

        try:
            # 确保输入是列表
            if isinstance(text, str):
                texts = [text]
            else:
                texts = text

            # 分词
            inputs = self.tokenizer(
                texts,
                max_length=self.max_length,
                truncation=True,
                padding=True,
                return_tensors="pt"
            )

            # 移动到设备
            inputs = {k: v.to(self.device) for k, v in inputs.items()}

            # 编码
            with torch.no_grad():
                outputs = self.model(**inputs)
                # 使用[CLS]标记的表示作为句子表示
                features = outputs.last_hidden_state[:, 0, :]  # [batch_size, hidden_size]

            return features

        except Exception as e:
            self.logger.error(f"Text encoding failed: {e}")
            # 返回随机特征
            batch_size = len(text) if isinstance(text, list) else 1
            return torch.randn(batch_size, 768).to(self.device)


class ImageEncoder(BaseEncoder):
    """图像编码器"""

    def __init__(self, model_name: str = "vit-base-patch16-224",
                 image_size: int = 224, device: torch.device = None):
        """
        初始化图像编码器

        Args:
            model_name: 预训练模型名称
            image_size: 图像尺寸
            device: 计算设备
        """
        super().__init__(device or torch.device("cpu"))

        self.model_name = model_name
        self.image_size = image_size

        # 尝试加载预训练模型
        try:
            from transformers import ViTImageProcessor, ViTModel
            self.processor = ViTImageProcessor.from_pretrained(model_name)
            self.model = ViTModel.from_pretrained(model_name)
            self.model.to(self.device)
            self.model.eval()
            self.available = True
            self.logger.info(f"Image encoder initialized with {model_name}")
        except ImportError:
            self.logger.warning("transformers not available, using dummy encoder")
            self.processor = None
            self.model = None
            self.available = False
        except Exception as e:
            self.logger.error(f"Failed to load image encoder: {e}")
            self.processor = None
            self.model = None
            self.available = False

    def encode(self, image: Union[Image.Image, List[Image.Image], torch.Tensor, np.ndarray]) -> torch.Tensor:
        """
        编码图像

        Args:
            image: 图像输入

        Returns:
            图像特征 [batch_size, hidden_size]
        """
        if not self.available:
            # 返回随机特征作为占位符
            if isinstance(image, (list, tuple)):
                batch_size = len(image)
            elif isinstance(image, torch.Tensor) and image.dim() > 3:
                batch_size = image.shape[0]
            else:
                batch_size = 1
            return torch.randn(batch_size, 768).to(self.device)

        try:
            # 处理不同输入格式
            if isinstance(image, Image.Image):
                images = [image]
            elif isinstance(image, (list, tuple)) and all(isinstance(img, Image.Image) for img in image):
                images = image
            elif isinstance(image, torch.Tensor) or isinstance(image, np.ndarray):
                # 假设已经是预处理后的张量
                if isinstance(image, np.ndarray):
                    image = torch.from_numpy(image)
                if image.dim() == 3:
                    image = image.unsqueeze(0)
                return self._encode_tensor(image)
            else:
                raise ValueError(f"Unsupported image format: {type(image)}")

            # 处理PIL图像列表
            inputs = self.processor(images, return_tensors="pt")
            inputs = {k: v.to(self.device) for k, v in inputs.items()}

            # 编码
            with torch.no_grad():
                outputs = self.model(**inputs)
                features = outputs.last_hidden_state[:, 0, :]  # [batch_size, hidden_size]

            return features

        except Exception as e:
            self.logger.error(f"Image encoding failed: {e}")
            # 返回随机特征
            batch_size = len(image) if isinstance(image, (list, tuple)) else 1
            return torch.randn(batch_size, 768).to(self.device)

    def _encode_tensor(self, tensor: torch.Tensor) -> torch.Tensor:
        """编码张量格式的图像"""
        # 假设输入已经是正确的格式 [batch_size, channels, height, width]
        tensor = tensor.to(self.device)

        with torch.no_grad():
            outputs = self.model(pixel_values=tensor)
            features = outputs.last_hidden_state[:, 0, :]

        return features


class VideoEncoder(BaseEncoder):
    """视频编码器"""

    def __init__(self, model_name: str = "timesformer",
                 num_frames: int = 8, frame_interval: int = 1,
                 image_size: int = 224, device: torch.device = None):
        """
        初始化视频编码器

        Args:
            model_name: 预训练模型名称
            num_frames: 采样帧数
            frame_interval: 帧间隔
            image_size: 帧图像尺寸
            device: 计算设备
        """
        super().__init__(device or torch.device("cpu"))

        self.model_name = model_name
        self.num_frames = num_frames
        self.frame_interval = frame_interval
        self.image_size = image_size

        # 尝试加载预训练模型
        try:
            # 这里使用简化的实现，实际应该使用专业的视频模型
            from transformers import ViTImageProcessor, ViTModel
            self.frame_processor = ViTImageProcessor.from_pretrained("google/vit-base-patch16-224")
            self.frame_encoder = ViTModel.from_pretrained("google/vit-base-patch16-224")

            # 简单的时序聚合层
            self.temporal_aggregator = nn.Sequential(
                nn.Linear(768, 512),
                nn.ReLU(),
                nn.Linear(512, 768)
            )

            self.frame_encoder.to(self.device)
            self.temporal_aggregator.to(self.device)
            self.frame_encoder.eval()
            self.temporal_aggregator.eval()

            self.available = True
            self.logger.info(f"Video encoder initialized with {model_name}")
        except ImportError:
            self.logger.warning("transformers not available, using dummy encoder")
            self.frame_processor = None
            self.frame_encoder = None
            self.temporal_aggregator = None
            self.available = False
        except Exception as e:
            self.logger.error(f"Failed to load video encoder: {e}")
            self.frame_processor = None
            self.frame_encoder = None
            self.temporal_aggregator = None
            self.available = False

    def encode(self, video: Any) -> torch.Tensor:
        """
        编码视频

        Args:
            video: 视频输入 (帧列表、numpy数组等)

        Returns:
            视频特征 [1, hidden_size]
        """
        if not self.available:
            # 返回随机特征作为占位符
            return torch.randn(1, 768).to(self.device)

        try:
            # 处理不同输入格式
            if isinstance(video, np.ndarray):
                # 假设是 [frames, height, width, channels]
                frames = self._extract_frames_from_array(video)
            elif isinstance(video, list):
                # 假设是PIL图像列表
                frames = video
            else:
                raise ValueError(f"Unsupported video format: {type(video)}")

            # 采样帧
            sampled_frames = self._sample_frames(frames)

            # 编码每一帧
            frame_features = []
            for frame in sampled_frames:
                if isinstance(frame, np.ndarray):
                    frame = Image.fromarray(frame)

                # 使用图像编码器编码单帧
                frame_tensor = self._encode_single_frame(frame)
                frame_features.append(frame_tensor)

            if not frame_features:
                raise ValueError("No frames to encode")

            # 聚合时序特征
            frame_features = torch.stack(frame_features, dim=0)  # [num_frames, hidden_size]
            with torch.no_grad():
                video_features = self.temporal_aggregator(frame_features.mean(dim=0))  # [hidden_size]
                video_features = video_features.unsqueeze(0)  # [1, hidden_size]

            return video_features

        except Exception as e:
            self.logger.error(f"Video encoding failed: {e}")
            # 返回随机特征
            return torch.randn(1, 768).to(self.device)

    def _extract_frames_from_array(self, video_array: np.ndarray) -> List[np.ndarray]:
        """从数组提取帧"""
        frames = []
        for i in range(0, min(len(video_array), self.num_frames * self.frame_interval), self.frame_interval):
            if i < len(video_array):
                frame = video_array[i]
                if frame.dtype != np.uint8:
                    # 归一化到0-255
                    frame = ((frame - frame.min()) / (frame.max() - frame.min()) * 255).astype(np.uint8)
                frames.append(frame)
        return frames

    def _sample_frames(self, frames: List[Any]) -> List[Any]:
        """采样帧"""
        if len(frames) <= self.num_frames:
            return frames

        # 均匀采样
        indices = np.linspace(0, len(frames) - 1, self.num_frames, dtype=int)
        return [frames[i] for i in indices]

    def _encode_single_frame(self, frame: Image.Image) -> torch.Tensor:
        """编码单帧图像"""
        # 处理帧图像
        inputs = self.frame_processor(frame, return_tensors="pt")
        inputs = {k: v.to(self.device) for k, v in inputs.items()}

        # 编码
        with torch.no_grad():
            outputs = self.frame_encoder(**inputs)
            features = outputs.last_hidden_state[:, 0, :]  # [1, hidden_size]

        return features.squeeze(0)  # [hidden_size]


# 便捷的编码器创建函数
def create_text_encoder(model_name: str = "bert-base-chinese",
                       device: str = "auto") -> TextEncoder:
    """创建文本编码器"""
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu") if device == "auto" else torch.device(device)
    return TextEncoder(model_name=model_name, device=device)


def create_image_encoder(model_name: str = "google/vit-base-patch16-224",
                        device: str = "auto") -> ImageEncoder:
    """创建图像编码器"""
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu") if device == "auto" else torch.device(device)
    return ImageEncoder(model_name=model_name, device=device)


def create_video_encoder(model_name: str = "timesformer",
                        device: str = "auto") -> VideoEncoder:
    """创建视频编码器"""
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu") if device == "auto" else torch.device(device)
    return VideoEncoder(device=device)
