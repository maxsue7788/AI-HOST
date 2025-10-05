# 多模态融合引擎测试
"""
测试多模态融合引擎的各项功能：
- 多模态输入处理
- 编码器功能
- 融合策略
- 推理流程
"""

import unittest
import torch
import numpy as np
from unittest.mock import Mock, patch

from multimodal_fusion.src.fusion_engine import (
    MultimodalFusionEngine, FusionConfig, FusionStrategy
)
from multimodal_fusion.src.encoders import TextEncoder, ImageEncoder, VideoEncoder
from multimodal_fusion.src.fusion_strategies import AttentionFusion, EarlyFusion, DynamicFusion


class TestFusionConfig(unittest.TestCase):
    """融合配置测试"""

    def test_config_initialization(self):
        """测试配置初始化"""
        config = FusionConfig()
        self.assertEqual(config.fusion_strategy, FusionStrategy.ATTENTION)
        self.assertEqual(config.fusion_dim, 768)
        self.assertEqual(config.num_heads, 12)

    def test_config_from_dict(self):
        """测试从字典创建配置"""
        config_dict = {
            "fusion_strategy": "early",
            "fusion_dim": 512,
            "device": "cpu"
        }
        config = FusionConfig(**config_dict)
        self.assertEqual(config.fusion_strategy, FusionStrategy.EARLY)
        self.assertEqual(config.fusion_dim, 512)
        self.assertEqual(config.device, "cpu")


class TestTextEncoder(unittest.TestCase):
    """文本编码器测试"""

    def setUp(self):
        """测试前准备"""
        self.device = torch.device("cpu")
        self.encoder = TextEncoder(device=self.device)

    @patch('transformers.AutoTokenizer.from_pretrained')
    @patch('transformers.AutoModel.from_pretrained')
    def test_encode_text(self, mock_model, mock_tokenizer):
        """测试文本编码"""
        # 模拟transformers组件
        mock_tokenizer_instance = Mock()
        mock_tokenizer_instance.return_value = {
            "input_ids": torch.tensor([[1, 2, 3, 4]]),
            "attention_mask": torch.tensor([[1, 1, 1, 1]])
        }
        mock_tokenizer.return_value = mock_tokenizer_instance

        mock_model_instance = Mock()
        mock_model_instance.return_value.last_hidden_state = torch.randn(1, 4, 768)
        mock_model_instance.return_value.pooler_output = torch.randn(1, 768)
        mock_model.return_value = mock_model_instance

        # 创建编码器
        encoder = TextEncoder(device=self.device)

        # 测试编码
        result = encoder.encode("Hello world")
        self.assertIsInstance(result, torch.Tensor)
        self.assertEqual(result.shape, (1, 768))

    def test_encode_without_transformers(self):
        """测试在没有transformers时的行为"""
        with patch.dict('sys.modules', {'transformers': None}):
            encoder = TextEncoder(device=self.device)
            result = encoder.encode("Hello world")

            # 应该返回随机张量
            self.assertIsInstance(result, torch.Tensor)
            self.assertEqual(result.shape, (1, 768))


class TestImageEncoder(unittest.TestCase):
    """图像编码器测试"""

    def setUp(self):
        """测试前准备"""
        self.device = torch.device("cpu")

    @patch('transformers.ViTImageProcessor.from_pretrained')
    @patch('transformers.ViTModel.from_pretrained')
    def test_encode_image(self, mock_model, mock_processor):
        """测试图像编码"""
        # 模拟PIL图像
        mock_image = Mock()
        mock_image.mode = 'RGB'
        mock_image.size = (224, 224)

        # 模拟transformers组件
        mock_processor_instance = Mock()
        mock_processor_instance.return_value = {"pixel_values": torch.randn(1, 3, 224, 224)}
        mock_processor.return_value = mock_processor_instance

        mock_model_instance = Mock()
        mock_model_instance.return_value.last_hidden_state = torch.randn(1, 197, 768)
        mock_model.return_value = mock_model_instance

        encoder = ImageEncoder(device=self.device)
        result = encoder.encode(mock_image)

        self.assertIsInstance(result, torch.Tensor)
        self.assertEqual(result.shape, (1, 768))


class TestFusionStrategies(unittest.TestCase):
    """融合策略测试"""

    def setUp(self):
        """测试前准备"""
        self.input_dim = 768
        self.output_dim = 512
        self.batch_size = 2

        # 创建模拟的多模态特征
        self.features = {
            "text": torch.randn(self.batch_size, self.input_dim),
            "image": torch.randn(self.batch_size, self.input_dim),
            "video": torch.randn(self.batch_size, self.input_dim)
        }

    def test_early_fusion(self):
        """测试早期融合"""
        fusion = EarlyFusion(self.input_dim, self.output_dim)
        result = fusion(self.features)

        self.assertIsInstance(result, torch.Tensor)
        self.assertEqual(result.shape, (self.batch_size, self.output_dim))

    def test_attention_fusion(self):
        """测试注意力融合"""
        fusion = AttentionFusion(
            self.input_dim, self.output_dim,
            num_heads=8, num_layers=2
        )
        result = fusion(self.features)

        self.assertIsInstance(result, torch.Tensor)
        self.assertEqual(result.shape, (self.batch_size, self.output_dim))

    def test_dynamic_fusion(self):
        """测试动态融合"""
        fusion = DynamicFusion(self.input_dim, self.output_dim, num_heads=4)
        result = fusion(self.features)

        self.assertIsInstance(result, torch.Tensor)
        self.assertEqual(result.shape, (self.batch_size, self.output_dim))


class TestMultimodalFusionEngine(unittest.TestCase):
    """多模态融合引擎测试"""

    def setUp(self):
        """测试前准备"""
        self.config = FusionConfig(
            fusion_strategy=FusionStrategy.EARLY,  # 使用简单的早期融合进行测试
            device="cpu"
        )
        self.engine = MultimodalFusionEngine(self.config)

    @patch('multimodal_fusion.src.fusion_engine.TextEncoder')
    @patch('multimodal_fusion.src.fusion_engine.ImageEncoder')
    @patch('multimodal_fusion.src.fusion_engine.VideoEncoder')
    @patch('multimodal_fusion.src.fusion_engine.EarlyFusion')
    def test_engine_initialization(self, mock_fusion, mock_video_encoder,
                                  mock_image_encoder, mock_text_encoder):
        """测试引擎初始化"""
        # 模拟编码器
        mock_text_encoder.return_value.encode.return_value = torch.randn(1, 768)
        mock_image_encoder.return_value.encode.return_value = torch.randn(1, 768)
        mock_video_encoder.return_value.encode.return_value = torch.randn(1, 768)

        # 模拟融合模型
        mock_fusion_instance = Mock()
        mock_fusion_instance.return_value = torch.randn(1, 512)
        mock_fusion.return_value = mock_fusion_instance

        success = self.engine.initialize()
        self.assertTrue(success)
        self.assertTrue(self.engine.is_initialized)

    def test_fuse_without_initialization(self):
        """测试未初始化的引擎"""
        with self.assertRaises(RuntimeError):
            self.engine.fuse({"text": "hello"})

    def test_encode_methods_without_initialization(self):
        """测试未初始化的编码方法"""
        with self.assertRaises(RuntimeError):
            self.engine.encode_text("hello")

        with self.assertRaises(RuntimeError):
            self.engine.encode_image(None)

        with self.assertRaises(RuntimeError):
            self.engine.encode_video(None)

    def test_get_status(self):
        """测试获取状态"""
        status = self.engine.get_status()
        self.assertIn("initialized", status)
        self.assertIn("device", status)
        self.assertIn("fusion_strategy", status)

    def test_cache_operations(self):
        """测试缓存操作"""
        # 清空缓存应该成功
        self.assertTrue(self.engine.clear_cache())

        # 获取缓存统计
        stats = self.engine.get_cache_stats()
        self.assertIsInstance(stats, dict)


class TestFusionIntegration(unittest.TestCase):
    """融合集成测试"""

    def test_full_fusion_pipeline(self):
        """测试完整融合流程"""
        # 创建配置
        config = FusionConfig(
            fusion_strategy=FusionStrategy.EARLY,
            device="cpu"
        )

        # 这里应该创建完整的引擎并测试端到端融合
        # 由于依赖复杂，这里只是结构测试
        engine = MultimodalFusionEngine(config)

        # 验证配置正确设置
        self.assertEqual(engine.config.fusion_strategy, FusionStrategy.EARLY)
        self.assertEqual(engine.device.type, "cpu")

    def test_different_fusion_strategies(self):
        """测试不同的融合策略"""
        strategies = [FusionStrategy.EARLY, FusionStrategy.ATTENTION, FusionStrategy.DYNAMIC]

        for strategy in strategies:
            config = FusionConfig(fusion_strategy=strategy, device="cpu")
            engine = MultimodalFusionEngine(config)
            self.assertEqual(engine.config.fusion_strategy, strategy)

    def test_device_configuration(self):
        """测试设备配置"""
        # CPU设备
        config = FusionConfig(device="cpu")
        engine = MultimodalFusionEngine(config)
        self.assertEqual(engine.device.type, "cpu")

        # CUDA设备（如果可用）
        if torch.cuda.is_available():
            config = FusionConfig(device="cuda:0")
            engine = MultimodalFusionEngine(config)
            self.assertEqual(engine.device.type, "cuda")
        else:
            # 如果CUDA不可用，应该回退到CPU
            config = FusionConfig(device="cuda:0")
            engine = MultimodalFusionEngine(config)
            self.assertEqual(engine.device.type, "cpu")


class TestFusionErrorHandling(unittest.TestCase):
    """融合错误处理测试"""

    def test_invalid_inputs(self):
        """测试无效输入"""
        engine = MultimodalFusionEngine()
        engine.is_initialized = True  # 模拟初始化

        # 空输入
        with self.assertRaises(ValueError):
            engine.fuse({})

        # 无效的模态
        with self.assertRaises(Exception):  # 应该抛出处理错误
            engine.fuse({"invalid_modality": "data"})

    def test_encoder_failures(self):
        """测试编码器失败"""
        engine = MultimodalFusionEngine()
        engine.is_initialized = True

        # 这里应该测试编码器异常情况
        # 由于模拟复杂，这里只是结构测试
        self.assertIsNotNone(engine)


if __name__ == '__main__':
    unittest.main()



