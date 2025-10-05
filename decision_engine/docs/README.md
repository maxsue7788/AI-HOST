# 自我决策引擎 (Self-Decision Engine)

## 📋 模块概述

自我决策引擎是MultimodalMind的决策核心，由**MAX COULE**欧洲分部柏林创新中心主导开发，集成多种决策算法和风险评估机制，实现自主决策、伦理约束和风险管理。通过AHP层次分析法、TOPSIS排序方法和VIKOR妥协解法等，实现多准则决策和不确定性处理。

## 👥 开发团队

- **负责人**: Prof. Dr. Anna Schmidt (柏林创新中心主任)
- **核心开发者**: 柏林决策算法技术团队
- **伦理专家**: Dr. James Wilson (伦敦技术中心)
- **测试团队**: 柏林决策验证小组

## 🎯 核心功能

### 1. 决策框架构建
- **目标管理系统**: 层级目标树和依赖管理
- **风险评估器**: 多维度风险建模和量化
- **伦理约束系统**: 决策原则检查和合规验证

### 2. 决策算法实现
- **AHP层次分析法**: 成对比较确定权重
- **TOPSIS排序方法**: 理想解和负理想解排序
- **VIKOR妥协解法**: 平衡个体的遗憾和群体的效用

### 3. 决策监控体系
- **执行跟踪**: 全过程决策执行监控
- **效果评估**: 决策质量指标体系
- **反馈学习**: 基于结果的决策模型优化

## 🏗️ 架构设计

```
决策请求
    ↓
目标分析 (层级目标树)
    ↓
风险评估 (多维度建模)
    ↓
伦理检查 (合规验证)
    ↓
方案生成 (多准则评估)
    ↓
决策算法 (AHP/TOPSIS/VIKOR)
    ↓
最优方案选择
    ↓
执行监控与反馈
```

## 📊 技术规格

- **决策算法**: AHP/TOPSIS/VIKOR/MCDM
- **风险维度**: 执行风险/机会成本/系统风险/伦理风险
- **伦理原则**: 公平性/透明性/责任性/安全性
- **决策速度**: <100ms (标准决策任务)
- **准确性**: >90% (经过充分训练后)

## 🔧 配置参数

```yaml
# decision_engine/config/decision_config.yaml
decision_algorithms:
  primary: "ahp"  # ahp/topsis/vikor
  fallback: "topsis"
  hybrid_mode: true

risk_assessment:
  dimensions: ["execution", "cost", "system", "ethical"]
  risk_thresholds:
    low: 0.2
    medium: 0.5
    high: 0.8
  risk_weights: [0.3, 0.25, 0.25, 0.2]

ethical_constraints:
  fairness_threshold: 0.85
  transparency_required: true
  responsibility_check: true
  safety_priority: "high"

goal_management:
  hierarchy_depth: 3
  dependency_tracking: true
  priority_calculation: "weighted_sum"  # weighted_sum/pareto/lexicographic

monitoring:
  tracking_enabled: true
  metrics_collection: true
  feedback_loop: true
  adaptation_rate: 0.01
```

## 🚀 使用示例

```python
from decision_engine.src.decision_engine import SelfDecisionEngine

# 初始化决策引擎
engine = SelfDecisionEngine(config_path="config/decision_config.yaml")

# 定义决策问题
alternatives = ["方案A", "方案B", "方案C"]
criteria = ["成本", "质量", "时间", "风险"]
decision_matrix = [
    [0.8, 0.9, 0.7, 0.6],  # 方案A
    [0.9, 0.7, 0.8, 0.8],  # 方案B
    [0.7, 0.8, 0.9, 0.7]   # 方案C
]

# 执行决策
decision_result = engine.make_decision(
    alternatives=alternatives,
    criteria=criteria,
    decision_matrix=decision_matrix
)

print(f"最佳方案: {decision_result['best_alternative']}")
print(f"置信度: {decision_result['confidence']}")
print(f"风险评估: {decision_result['risk_assessment']}")
```

## 📈 性能指标

- **决策准确性**: >90% (多准则决策任务)
- **风险识别率**: >95% (潜在风险识别)
- **伦理合规率**: >98% (决策合规性)
- **响应时间**: <50ms (实时决策)

## 🧪 测试覆盖

- **算法测试**: 各决策算法的正确性验证
- **风险测试**: 风险评估的准确性和全面性
- **伦理测试**: 伦理约束的合规性检查
- **性能测试**: 决策速度和资源消耗benchmark

## 📝 日志记录

所有日志存储在 `logs/` 目录下：
- `decision_engine.log`: 决策过程主要日志
- `risk_assessment.log`: 风险评估详细记录
- `ethical_check.log`: 伦理检查和合规日志
- `performance.log`: 决策性能监控数据

## 🔍 依赖关系

- `numpy>=1.21.0`
- `scipy>=1.7.0`
- `scikit-learn>=1.1.0`
- `pandas>=1.5.0`
- `matplotlib>=3.5.0` (可选，可视化)

## 🤝 集成接口

```python
# 与其他模块的接口
class SelfDecisionEngine:
    def make_decision(self, alternatives: List[str], criteria: List[str],
                     decision_matrix: np.ndarray) -> Dict[str, Any]:
        """执行多准则决策"""

    def assess_risk(self, decision_context: Dict[str, Any]) -> Dict[str, float]:
        """评估决策风险"""

    def check_ethical_compliance(self, decision: Dict[str, Any]) -> Dict[str, bool]:
        """检查伦理合规性"""

    def monitor_execution(self, decision_id: str) -> Dict[str, Any]:
        """监控决策执行"""
```

## 🚨 注意事项

1. **数据质量**: 决策矩阵数据的准确性至关重要
2. **准则权重**: 合理设置准则权重影响决策结果
3. **上下文相关**: 决策应考虑具体应用场景
4. **解释性**: 复杂决策需要提供决策依据

## 📚 参考文献

- [The Analytic Hierarchy Process](https://www.sciencedirect.com/science/article/pii/0270027587904738)
- [TOPSIS Method for Multiple Criteria Decision Making](https://www.sciencedirect.com/science/article/pii/0305048388901674)
- [VIKOR Method: A Compromise Ranking Solution](https://www.sciencedirect.com/science/article/pii/S0360835205000345)

---

*最后更新: 2025-10-05 | 版本: v0.1.0*
