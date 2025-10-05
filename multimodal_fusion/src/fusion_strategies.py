# 融合策略
"""
MultimodalMind 多模态融合策略实现

提供不同的多模态融合方法：
- 早期融合 (Early Fusion)
- 注意力融合 (Attention Fusion)
- 动态融合 (Dynamic Fusion)
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
from typing import Dict, Any, Optional
import math


class BaseFusion(nn.Module):
    """融合策略基类"""

    def __init__(self, input_dim: int, output_dim: int):
        """
        初始化融合策略

        Args:
            input_dim: 输入特征维度
            output_dim: 输出特征维度
        """
        super().__init__()
        self.input_dim = input_dim
        self.output_dim = output_dim

    def forward(self, features: Dict[str, torch.Tensor]) -> torch.Tensor:
        """
        前向传播

        Args:
            features: 各模态特征字典
                {
                    "text": [batch_size, text_dim],
                    "image": [batch_size, image_dim],
                    "video": [batch_size, video_dim]
                }

        Returns:
            融合后的特征 [batch_size, output_dim]
        """
        raise NotImplementedError


class EarlyFusion(BaseFusion):
    """早期融合策略"""

    def __init__(self, input_dim: int, output_dim: int, dropout: float = 0.1):
        """
        初始化早期融合

        Args:
            input_dim: 输入特征维度
            output_dim: 输出特征维度
            dropout: dropout率
        """
        super().__init__(input_dim, output_dim)

        # 投影层，确保所有模态特征维度一致
        self.projections = nn.ModuleDict()

        # 融合层
        total_dim = 0  # 将在forward中动态计算
        self.fusion_layer = None
        self.dropout = nn.Dropout(dropout)

        self._initialized = False

    def forward(self, features: Dict[str, torch.Tensor]) -> torch.Tensor:
        """
        早期融合：直接拼接各模态特征

        Args:
            features: 各模态特征

        Returns:
            融合特征
        """
        if not features:
            raise ValueError("No features provided for fusion")

        # 初始化投影层和融合层
        if not self._initialized:
            self._init_layers(features)

        # 投影各模态特征到统一维度
        projected_features = []
        for modality, feature in features.items():
            if modality in self.projections:
                projected = self.projections[modality](feature)
                projected_features.append(projected)

        if not projected_features:
            raise ValueError("No valid features after projection")

        # 拼接特征
        concatenated = torch.cat(projected_features, dim=-1)  # [batch_size, total_dim]

        # 融合
        fused = self.fusion_layer(concatenated)
        fused = self.dropout(fused)

        return fused

    def _init_layers(self, features: Dict[str, torch.Tensor]):
        """初始化层"""
        # 为每个模态创建投影层
        for modality, feature in features.items():
            feature_dim = feature.shape[-1]
            if feature_dim != self.input_dim:
                self.projections[modality] = nn.Linear(feature_dim, self.input_dim)
            else:
                self.projections[modality] = nn.Identity()

        # 计算总维度
        total_dim = len(features) * self.input_dim

        # 创建融合层
        self.fusion_layer = nn.Sequential(
            nn.Linear(total_dim, self.output_dim),
            nn.LayerNorm(self.output_dim),
            nn.ReLU()
        )

        self._initialized = True


class AttentionFusion(BaseFusion):
    """注意力融合策略"""

    def __init__(self, input_dim: int, output_dim: int,
                 num_heads: int = 8, num_layers: int = 6,
                 dropout: float = 0.1):
        """
        初始化注意力融合

        Args:
            input_dim: 输入特征维度
            output_dim: 输出特征维度
            num_heads: 注意力头数
            num_layers: 层数
            dropout: dropout率
        """
        super().__init__(input_dim, output_dim)

        self.num_heads = num_heads
        self.num_layers = num_layers

        # 模态投影层
        self.modality_projections = nn.ModuleDict()

        # 交叉注意力层
        self.cross_attention_layers = nn.ModuleList([
            CrossAttentionLayer(input_dim, num_heads, dropout)
            for _ in range(num_layers)
        ])

        # 输出投影
        self.output_projection = nn.Sequential(
            nn.Linear(input_dim, output_dim),
            nn.LayerNorm(output_dim),
            nn.Dropout(dropout)
        )

        self._initialized = False

    def forward(self, features: Dict[str, torch.Tensor]) -> torch.Tensor:
        """
        注意力融合：使用交叉注意力机制

        Args:
            features: 各模态特征

        Returns:
            融合特征
        """
        if not features:
            raise ValueError("No features provided for fusion")

        # 初始化投影层
        if not self._initialized:
            self._init_projections(features)

        # 投影各模态特征
        projected_features = {}
        for modality, feature in features.items():
            projected_features[modality] = self.modality_projections[modality](feature)

        # 多层交叉注意力融合
        fused_features = self._multi_modal_attention(projected_features)

        # 输出投影
        output = self.output_projection(fused_features)

        return output

    def _init_projections(self, features: Dict[str, torch.Tensor]):
        """初始化投影层"""
        for modality, feature in features.items():
            feature_dim = feature.shape[-1]
            if feature_dim != self.input_dim:
                self.modality_projections[modality] = nn.Linear(feature_dim, self.input_dim)
            else:
                self.modality_projections[modality] = nn.Identity()

        self._initialized = True

    def _multi_modal_attention(self, features: Dict[str, torch.Tensor]) -> torch.Tensor:
        """多模态注意力融合"""
        # 将所有模态特征拼接作为初始融合特征
        modality_features = list(features.values())

        if len(modality_features) == 1:
            return modality_features[0]

        # 使用第一个模态作为查询，其它作为键值
        query = modality_features[0]  # [batch_size, dim]
        keys_values = torch.stack(modality_features, dim=1)  # [batch_size, num_modalities, dim]

        # 多层注意力
        current = query
        for layer in self.cross_attention_layers:
            current = layer(current, keys_values)

        return current


class CrossAttentionLayer(nn.Module):
    """交叉注意力层"""

    def __init__(self, dim: int, num_heads: int, dropout: float = 0.1):
        """
        初始化交叉注意力层

        Args:
            dim: 特征维度
            num_heads: 注意力头数
            dropout: dropout率
        """
        super().__init__()

        self.dim = dim
        self.num_heads = num_heads
        self.head_dim = dim // num_heads

        assert self.head_dim * num_heads == dim, "dim must be divisible by num_heads"

        self.q_proj = nn.Linear(dim, dim)
        self.k_proj = nn.Linear(dim, dim)
        self.v_proj = nn.Linear(dim, dim)
        self.out_proj = nn.Linear(dim, dim)

        self.dropout = nn.Dropout(dropout)

    def forward(self, query: torch.Tensor, keys_values: torch.Tensor) -> torch.Tensor:
        """
        前向传播

        Args:
            query: 查询特征 [batch_size, dim]
            keys_values: 键值特征 [batch_size, num_modalities, dim]

        Returns:
            输出特征 [batch_size, dim]
        """
        batch_size = query.shape[0]

        # 线性投影
        q = self.q_proj(query).view(batch_size, self.num_heads, self.head_dim)  # [batch, heads, head_dim]
        k = self.k_proj(keys_values).view(batch_size, -1, self.num_heads, self.head_dim)  # [batch, modalities, heads, head_dim]
        v = self.v_proj(keys_values).view(batch_size, -1, self.num_heads, self.head_dim)  # [batch, modalities, heads, head_dim]

        # 转置以适应注意力计算
        q = q.transpose(0, 1)  # [heads, batch, head_dim]
        k = k.transpose(1, 2)  # [batch, heads, modalities, head_dim]
        v = v.transpose(1, 2)  # [batch, heads, modalities, head_dim]

        # 计算注意力
        scale = math.sqrt(self.head_dim)
        attn_weights = torch.matmul(q.unsqueeze(2), k.transpose(-2, -1)) / scale  # [heads, batch, 1, modalities]
        attn_weights = F.softmax(attn_weights, dim=-1)
        attn_weights = self.dropout(attn_weights)

        # 应用注意力
        attended = torch.matmul(attn_weights, v)  # [heads, batch, 1, head_dim]
        attended = attended.squeeze(2).transpose(0, 1)  # [batch, heads, head_dim]
        attended = attended.reshape(batch_size, self.dim)  # [batch, dim]

        # 输出投影
        output = self.out_proj(attended)

        return output


class DynamicFusion(BaseFusion):
    """动态融合策略"""

    def __init__(self, input_dim: int, output_dim: int,
                 num_heads: int = 8, dropout: float = 0.1):
        """
        初始化动态融合

        Args:
            input_dim: 输入特征维度
            output_dim: 输出特征维度
            num_heads: 注意力头数
            dropout: dropout率
        """
        super().__init__(input_dim, output_dim)

        self.num_heads = num_heads

        # 模态投影
        self.modality_projections = nn.ModuleDict()

        # 动态权重生成器
        self.weight_generator = nn.Sequential(
            nn.Linear(input_dim * 2, input_dim),
            nn.ReLU(),
            nn.Linear(input_dim, 1),
            nn.Sigmoid()
        )

        # 融合注意力
        self.fusion_attention = nn.MultiheadAttention(
            embed_dim=input_dim,
            num_heads=num_heads,
            dropout=dropout,
            batch_first=True
        )

        # 输出层
        self.output_layer = nn.Sequential(
            nn.Linear(input_dim, output_dim),
            nn.LayerNorm(output_dim),
            nn.Dropout(dropout)
        )

        self._initialized = False

    def forward(self, features: Dict[str, torch.Tensor]) -> torch.Tensor:
        """
        动态融合：根据内容动态调整融合权重

        Args:
            features: 各模态特征

        Returns:
            融合特征
        """
        if not features:
            raise ValueError("No features provided for fusion")

        # 初始化投影层
        if not self._initialized:
            self._init_projections(features)

        # 投影各模态特征
        projected_features = {}
        for modality, feature in features.items():
            projected_features[modality] = self.modality_projections[modality](feature)

        # 计算动态权重
        modality_list = list(projected_features.keys())
        feature_list = list(projected_features.values())

        if len(feature_list) == 1:
            return self.output_layer(feature_list[0])

        # 两两计算权重
        weights = self._compute_dynamic_weights(feature_list)

        # 加权融合
        weighted_sum = torch.zeros_like(feature_list[0])
        for i, feature in enumerate(feature_list):
            weighted_sum += weights[i] * feature

        # 应用注意力机制
        attended, _ = self.fusion_attention(
            weighted_sum.unsqueeze(1),  # query
            torch.stack(feature_list, dim=1),  # key
            torch.stack(feature_list, dim=1)   # value
        )
        attended = attended.squeeze(1)

        # 输出
        output = self.output_layer(attended)

        return output

    def _init_projections(self, features: Dict[str, torch.Tensor]):
        """初始化投影层"""
        for modality, feature in features.items():
            feature_dim = feature.shape[-1]
            if feature_dim != self.input_dim:
                self.modality_projections[modality] = nn.Linear(feature_dim, self.input_dim)
            else:
                self.modality_projections[modality] = nn.Identity()

        self._initialized = True

    def _compute_dynamic_weights(self, features: list) -> torch.Tensor:
        """
        计算动态权重

        Args:
            features: 特征列表

        Returns:
            权重张量
        """
        num_modalities = len(features)
        batch_size = features[0].shape[0]

        # 计算每对模态间的相似性
        similarities = []
        for i in range(num_modalities):
            for j in range(num_modalities):
                if i != j:
                    # 计算余弦相似性
                    sim = F.cosine_similarity(features[i], features[j], dim=-1)
                    similarities.append(sim)

        # 简单的权重计算（可以扩展为更复杂的策略）
        weights = torch.ones(num_modalities, device=features[0].device, dtype=features[0].dtype)
        weights = weights / num_modalities  # 平均权重

        return weights


# 便捷的融合策略创建函数
def create_early_fusion(input_dim: int, output_dim: int,
                       dropout: float = 0.1) -> EarlyFusion:
    """创建早期融合策略"""
    return EarlyFusion(input_dim, output_dim, dropout)


def create_attention_fusion(input_dim: int, output_dim: int,
                           num_heads: int = 8, num_layers: int = 6,
                           dropout: float = 0.1) -> AttentionFusion:
    """创建注意力融合策略"""
    return AttentionFusion(input_dim, output_dim, num_heads, num_layers, dropout)


def create_dynamic_fusion(input_dim: int, output_dim: int,
                         num_heads: int = 8, dropout: float = 0.1) -> DynamicFusion:
    """创建动态融合策略"""
    return DynamicFusion(input_dim, output_dim, num_heads, dropout)



