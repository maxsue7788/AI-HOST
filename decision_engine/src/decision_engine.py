# 自我决策引擎
"""
MultimodalMind 自我决策引擎核心实现

提供多准则决策和风险评估能力：
- AHP层次分析法
- TOPSIS排序方法
- VIKOR妥协解法
- 风险评估和伦理约束
"""

import numpy as np
from typing import Any, Dict, List, Optional, Union, Tuple
from dataclasses import dataclass
from enum import Enum
import logging


class DecisionAlgorithm(Enum):
    """决策算法"""
    AHP = "ahp"        # 层次分析法
    TOPSIS = "topsis" # 排序优劣解距离法
    VIKOR = "vikor"   # 多准则妥协解法


@dataclass
class DecisionConfig:
    """决策配置"""
    algorithm: DecisionAlgorithm = DecisionAlgorithm.AHP
    risk_threshold: float = 0.7
    ethics_enabled: bool = True
    fairness_weight: float = 0.8
    transparency_required: bool = True


class SelfDecisionEngine:
    """自我决策引擎"""

    def __init__(self, config: Optional[DecisionConfig] = None):
        """
        初始化决策引擎

        Args:
            config: 决策配置
        """
        self.logger = logging.getLogger("decision_engine")
        self.config = config or DecisionConfig()

        # 决策历史
        self.decision_history = []
        self.risk_assessments = []

        self.logger.info("SelfDecisionEngine initialized")

    def make_decision(self, alternatives: List[str], criteria: List[str],
                     decision_matrix: np.ndarray) -> Dict[str, Any]:
        """
        制定决策

        Args:
            alternatives: 备选方案列表
            criteria: 准则列表
            decision_matrix: 决策矩阵 [alternatives x criteria]

        Returns:
            决策结果字典
        """
        self.logger.info(f"Making decision with {len(alternatives)} alternatives and {len(criteria)} criteria")

        if self.config.algorithm == DecisionAlgorithm.AHP:
            result = self._ahp_decision(alternatives, criteria, decision_matrix)
        elif self.config.algorithm == DecisionAlgorithm.TOPSIS:
            result = self._topsis_decision(alternatives, criteria, decision_matrix)
        elif self.config.algorithm == DecisionAlgorithm.VIKOR:
            result = self._vikor_decision(alternatives, criteria, decision_matrix)

        # 风险评估
        risk_assessment = self._assess_risks(result, alternatives, criteria)

        # 伦理检查
        if self.config.ethics_enabled:
            ethics_check = self._check_ethics(result, alternatives)
        else:
            ethics_check = {"passed": True, "issues": []}

        # 构建完整结果
        decision_result = {
            "best_alternative": result["best_alternative"],
            "rankings": result["rankings"],
            "scores": result["scores"],
            "algorithm": self.config.algorithm.value,
            "confidence": result.get("confidence", 0.8),
            "risk_assessment": risk_assessment,
            "ethics_check": ethics_check,
            "timestamp": np.datetime64('now')
        }

        # 记录决策历史
        self.decision_history.append(decision_result)

        self.logger.info(f"Decision made: {decision_result['best_alternative']}")
        return decision_result

    def _ahp_decision(self, alternatives: List[str], criteria: List[str],
                     decision_matrix: np.ndarray) -> Dict[str, Any]:
        """AHP决策方法"""
        # 简化的AHP实现
        # 计算准则权重（假设相等权重）
        num_criteria = len(criteria)
        weights = np.ones(num_criteria) / num_criteria

        # 计算各方案得分
        scores = np.dot(decision_matrix, weights)

        # 排序
        rankings = np.argsort(scores)[::-1]
        best_idx = rankings[0]

        return {
            "best_alternative": alternatives[best_idx],
            "rankings": [alternatives[i] for i in rankings],
            "scores": scores.tolist(),
            "weights": weights.tolist(),
            "confidence": 0.8
        }

    def _topsis_decision(self, alternatives: List[str], criteria: List[str],
                        decision_matrix: np.ndarray) -> Dict[str, Any]:
        """TOPSIS决策方法"""
        # 标准化决策矩阵
        normalized_matrix = decision_matrix / np.sqrt(np.sum(decision_matrix ** 2, axis=0))

        # 假设所有准则都是效益型（越大越好）
        weights = np.ones(len(criteria)) / len(criteria)

        # 加权标准化矩阵
        weighted_matrix = normalized_matrix * weights

        # 确定理想解和负理想解
        ideal_solution = np.max(weighted_matrix, axis=0)
        negative_ideal_solution = np.min(weighted_matrix, axis=0)

        # 计算距离
        distance_to_ideal = np.sqrt(np.sum((weighted_matrix - ideal_solution) ** 2, axis=1))
        distance_to_negative = np.sqrt(np.sum((weighted_matrix - negative_ideal_solution) ** 2, axis=1))

        # 计算相似度
        similarity = distance_to_negative / (distance_to_ideal + distance_to_negative)

        # 排序
        rankings = np.argsort(similarity)[::-1]
        best_idx = rankings[0]

        return {
            "best_alternative": alternatives[best_idx],
            "rankings": [alternatives[i] for i in rankings],
            "scores": similarity.tolist(),
            "confidence": 0.85
        }

    def _vikor_decision(self, alternatives: List[str], criteria: List[str],
                       decision_matrix: np.ndarray) -> Dict[str, Any]:
        """VIKOR决策方法"""
        # 简化的VIKOR实现
        # 标准化
        normalized_matrix = decision_matrix / np.sqrt(np.sum(decision_matrix ** 2, axis=0))

        weights = np.ones(len(criteria)) / len(criteria)
        weighted_matrix = normalized_matrix * weights

        # 理想解
        ideal = np.max(weighted_matrix, axis=0)

        # 计算S和R值
        s_values = np.sum((ideal - weighted_matrix) ** 2, axis=1)
        r_values = np.max(np.abs(ideal - weighted_matrix), axis=1)

        # 计算Q值 (妥协解)
        s_min, s_max = np.min(s_values), np.max(s_values)
        r_min, r_max = np.min(r_values), np.max(r_values)

        v = 0.5  # 权重参数
        q_values = v * (s_values - s_min) / (s_max - s_min) + (1 - v) * (r_values - r_min) / (r_max - r_min)

        # 排序
        rankings = np.argsort(q_values)
        best_idx = rankings[0]

        return {
            "best_alternative": alternatives[best_idx],
            "rankings": [alternatives[i] for i in rankings],
            "scores": q_values.tolist(),
            "confidence": 0.75
        }

    def _assess_risks(self, decision_result: Dict[str, Any],
                     alternatives: List[str], criteria: List[str]) -> Dict[str, Any]:
        """评估决策风险"""
        best_alternative = decision_result["best_alternative"]
        scores = decision_result.get("scores", [])

        # 简化的风险评估
        risk_factors = {
            "uncertainty": np.std(scores) if scores else 0.5,
            "competition": len(alternatives) / 10.0,  # 备选方案越多风险越大
            "complexity": len(criteria) / 5.0  # 准则越多复杂度越高
        }

        overall_risk = np.mean(list(risk_factors.values()))
        risk_level = "low" if overall_risk < 0.3 else "medium" if overall_risk < 0.7 else "high"

        risk_assessment = {
            "overall_risk": overall_risk,
            "risk_level": risk_level,
            "risk_factors": risk_factors,
            "recommendations": self._generate_risk_recommendations(risk_level)
        }

        self.risk_assessments.append(risk_assessment)
        return risk_assessment

    def _generate_risk_recommendations(self, risk_level: str) -> List[str]:
        """生成风险建议"""
        recommendations = {
            "low": ["继续执行当前决策", "监控实施过程"],
            "medium": ["制定风险缓解计划", "准备备用方案", "加强监控"],
            "high": ["重新评估决策", "收集更多信息", "咨询专家意见", "考虑推迟决策"]
        }
        return recommendations.get(risk_level, [])

    def _check_ethics(self, decision_result: Dict[str, Any],
                     alternatives: List[str]) -> Dict[str, Any]:
        """伦理检查"""
        issues = []

        # 公平性检查（简化）
        scores = decision_result.get("scores", [])
        if scores and np.std(scores) > 0.8:
            issues.append("方案间差异过大，可能存在公平性问题")

        # 透明性检查
        if not decision_result.get("algorithm"):
            issues.append("决策过程不够透明")

        # 其他伦理检查...

        return {
            "passed": len(issues) == 0,
            "issues": issues,
            "compliance_score": max(0, 1.0 - len(issues) * 0.2)
        }

    def get_decision_history(self, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        获取决策历史

        Args:
            limit: 限制数量

        Returns:
            决策历史列表
        """
        history = self.decision_history
        if limit:
            history = history[-limit:]
        return history

    def get_performance_stats(self) -> Dict[str, Any]:
        """
        获取性能统计

        Returns:
            性能统计信息
        """
        if not self.decision_history:
            return {}

        total_decisions = len(self.decision_history)
        avg_confidence = np.mean([d.get("confidence", 0) for d in self.decision_history])
        risk_distribution = {}

        for assessment in self.risk_assessments:
            level = assessment.get("risk_level", "unknown")
            risk_distribution[level] = risk_distribution.get(level, 0) + 1

        return {
            "total_decisions": total_decisions,
            "average_confidence": avg_confidence,
            "risk_distribution": risk_distribution,
            "ethics_pass_rate": sum(1 for d in self.decision_history
                                  if d.get("ethics_check", {}).get("passed", False)) / total_decisions
        }


# 便捷函数
def create_decision_engine(config_path: Optional[str] = None) -> SelfDecisionEngine:
    """
    创建决策引擎

    Args:
        config_path: 配置文件路径

    Returns:
        决策引擎实例
    """
    config = DecisionConfig()
    if config_path:
        # 这里应该加载配置文件
        pass

    return SelfDecisionEngine(config)



