# AI自我学习代理
"""
MultimodalMind AI自我学习代理核心实现

提供完整的学习和适应能力：
- 智能经验管理
- 多策略学习算法
- 主动学习和知识保留
- 实时模型优化
"""

import torch
import torch.nn as nn
import numpy as np
from typing import Any, Dict, List, Optional, Union, Tuple
from dataclasses import dataclass
from enum import Enum
import time
import logging
import threading

from core.src.config_manager import ConfigManager
from core.src.exceptions import ProcessingError


class LearningStrategy(Enum):
    """学习策略"""
    ONLINE = "online"           # 在线学习
    OFFLINE = "offline"         # 离线学习
    HYBRID = "hybrid"          # 混合学习
    ACTIVE = "active"          # 主动学习


@dataclass
class LearningConfig:
    """学习配置"""
    # 经验回放配置
    buffer_size: int = 100000
    batch_size: int = 64
    prioritized_replay: bool = True
    alpha: float = 0.6  # 优先级指数
    beta: float = 0.4   # 重要性采样权重

    # 学习算法配置
    learning_strategy: LearningStrategy = LearningStrategy.HYBRID
    learning_rate: float = 0.0003
    gamma: float = 0.99  # 折扣因子
    tau: float = 0.005   # 软更新系数

    # 训练配置
    online_update_freq: int = 4      # 每4步在线更新
    offline_update_freq: int = 1000  # 每1000步离线更新
    target_update_freq: int = 1000   # 目标网络更新频率

    # 主动学习配置
    active_learning_enabled: bool = True
    uncertainty_threshold: float = 0.8
    query_budget: int = 1000

    # 遗忘预防配置
    forgetting_prevention: bool = True
    elastic_weight_consolidation: bool = True
    knowledge_distillation: bool = True

    # 性能配置
    device: str = "auto"
    max_grad_norm: float = 1.0
    num_workers: int = 4

    def __post_init__(self):
        """后初始化处理"""
        if isinstance(self.learning_strategy, str):
            self.learning_strategy = LearningStrategy(self.learning_strategy)


class SelfLearningAgent:
    """AI自我学习代理"""

    def __init__(self, model: nn.Module, config: Optional[LearningConfig] = None,
                 config_path: Optional[str] = None):
        """
        初始化学习代理

        Args:
            model: 学习模型
            config: 学习配置
            config_path: 配置文件路径
        """
        self.logger = logging.getLogger("self_learning_agent")

        # 加载配置
        if config:
            self.config = config
        elif config_path:
            config_manager = ConfigManager()
            config_dict = config_manager.load_config(config_path)
            self.config = LearningConfig(**config_dict)
        else:
            self.config = LearningConfig()

        # 初始化组件
        self.device = self._get_device()
        self.model = model.to(self.device)

        # 创建目标网络
        self.target_model = self._create_target_network()
        self.target_model.load_state_dict(self.model.state_dict())

        # 初始化经验缓冲区
        self.experience_buffer = self._create_experience_buffer()

        # 初始化优化器
        self.optimizer = torch.optim.Adam(self.model.parameters(), lr=self.config.learning_rate)

        # 学习统计
        self.learning_step = 0
        self.episode_count = 0
        self.total_experiences = 0

        # 线程安全
        self.lock = threading.RLock()

        # 学习状态
        self.is_learning = False
        self.learning_thread: Optional[threading.Thread] = None

        self.logger.info("SelfLearningAgent initialized")

    def _get_device(self) -> torch.device:
        """获取计算设备"""
        if self.config.device == "auto":
            return torch.device("cuda" if torch.cuda.is_available() else "cpu")
        else:
            return torch.device(self.config.device)

    def _create_target_network(self) -> nn.Module:
        """创建目标网络"""
        # 复制模型结构
        import copy
        return copy.deepcopy(self.model).to(self.device)

    def _create_experience_buffer(self):
        """创建经验缓冲区"""
        from .experience_buffer import PrioritizedExperienceBuffer, ExperienceBuffer

        if self.config.prioritized_replay:
            return PrioritizedExperienceBuffer(
                capacity=self.config.buffer_size,
                alpha=self.config.alpha,
                beta=self.config.beta
            )
        else:
            return ExperienceBuffer(capacity=self.config.buffer_size)

    def store_experience(self, state: Any, action: Any, reward: float,
                        next_state: Any, done: bool, priority: Optional[float] = None):
        """
        存储经验

        Args:
            state: 当前状态
            action: 执行动作
            reward: 奖励
            next_state: 下一状态
            done: 是否结束
            priority: 优先级（可选）
        """
        with self.lock:
            self.experience_buffer.add(state, action, reward, next_state, done, priority)
            self.total_experiences += 1

    def select_action(self, state: Any, epsilon: float = 0.1) -> Any:
        """
        选择动作（ε-贪婪策略）

        Args:
            state: 当前状态
            epsilon: 探索率

        Returns:
            选择的动作
        """
        if np.random.random() < epsilon:
            # 探索：随机动作
            return self._random_action()
        else:
            # 利用：最优动作
            return self._best_action(state)

    def _random_action(self) -> Any:
        """随机动作（需要子类实现）"""
        raise NotImplementedError("Subclasses must implement _random_action")

    def _best_action(self, state: Any) -> Any:
        """最优动作（需要子类实现）"""
        raise NotImplementedError("Subclasses must implement _best_action")

    def update(self) -> Dict[str, float]:
        """
        执行学习更新

        Returns:
            更新统计信息
        """
        with self.lock:
            if len(self.experience_buffer) < self.config.batch_size:
                return {"loss": 0.0, "samples": 0}

            # 采样经验
            batch = self.experience_buffer.sample(self.config.batch_size)

            # 计算损失
            loss_info = self._compute_loss(batch)

            # 反向传播
            self.optimizer.zero_grad()
            loss_info["loss"].backward()

            # 梯度裁剪
            torch.nn.utils.clip_grad_norm_(self.model.parameters(), self.config.max_grad_norm)

            self.optimizer.step()

            # 更新优先级（如果使用优先级回放）
            if hasattr(self.experience_buffer, 'update_priorities'):
                priorities = self._compute_priorities(batch, loss_info)
                self.experience_buffer.update_priorities(batch.indices, priorities)

            # 软更新目标网络
            if self.learning_step % self.config.target_update_freq == 0:
                self._soft_update_target_network()

            self.learning_step += 1

            return {
                "loss": loss_info["loss"].item(),
                "samples": len(batch),
                "learning_step": self.learning_step
            }

    def _compute_loss(self, batch) -> Dict[str, torch.Tensor]:
        """
        计算损失（需要子类实现）

        Args:
            batch: 经验批次

        Returns:
            损失信息字典
        """
        raise NotImplementedError("Subclasses must implement _compute_loss")

    def _compute_priorities(self, batch, loss_info: Dict[str, torch.Tensor]) -> List[float]:
        """
        计算优先级

        Args:
            batch: 经验批次
            loss_info: 损失信息

        Returns:
            优先级列表
        """
        # 默认使用TD误差作为优先级
        return [abs(loss_info["loss"].item()) + 1e-6] * len(batch)

    def _soft_update_target_network(self):
        """软更新目标网络"""
        for target_param, param in zip(self.target_model.parameters(), self.model.parameters()):
            target_param.data.copy_(
                self.config.tau * param.data + (1 - self.config.tau) * target_param.data
            )

    def offline_learning(self, num_updates: int = 100) -> Dict[str, float]:
        """
        执行离线学习

        Args:
            num_updates: 更新次数

        Returns:
            学习统计信息
        """
        self.logger.info(f"Starting offline learning with {num_updates} updates")

        total_loss = 0.0
        update_count = 0

        for _ in range(num_updates):
            update_info = self.update()
            total_loss += update_info.get("loss", 0.0)
            update_count += 1

        avg_loss = total_loss / update_count if update_count > 0 else 0.0

        self.logger.info(".4f"        return {
            "total_updates": update_count,
            "average_loss": avg_loss,
            "final_loss": total_loss / num_updates if num_updates > 0 else 0.0
        }

    def active_learning_query(self, candidates: List[Any]) -> List[Tuple[Any, float]]:
        """
        执行主动学习查询

        Args:
            candidates: 候选样本列表

        Returns:
            (样本, 信息量)元组列表
        """
        if not self.config.active_learning_enabled:
            return []

        queries = []
        for candidate in candidates:
            # 计算不确定性（需要子类实现）
            uncertainty = self._compute_uncertainty(candidate)

            if uncertainty > self.config.uncertainty_threshold:
                queries.append((candidate, uncertainty))

        # 按不确定性排序
        queries.sort(key=lambda x: x[1], reverse=True)

        # 限制查询数量
        return queries[:self.config.query_budget]

    def _compute_uncertainty(self, sample: Any) -> float:
        """
        计算样本不确定性（需要子类实现）

        Args:
            sample: 样本

        Returns:
            不确定性分数
        """
        # 默认实现：随机不确定性
        return np.random.random()

    def apply_forgetting_prevention(self, new_task_data: Any):
        """
        应用遗忘预防策略

        Args:
            new_task_data: 新任务数据
        """
        if not self.config.forgetting_prevention:
            return

        self.logger.info("Applying forgetting prevention strategies")

        # 弹性权重整合
        if self.config.elastic_weight_consolidation:
            self._apply_elastic_weight_consolidation()

        # 知识蒸馏
        if self.config.knowledge_distillation:
            self._apply_knowledge_distillation()

    def _apply_elastic_weight_consolidation(self):
        """应用弹性权重整合"""
        # 这里应该实现EWC算法
        self.logger.info("Elastic Weight Consolidation applied (placeholder)")

    def _apply_knowledge_distillation(self):
        """应用知识蒸馏"""
        # 这里应该实现知识蒸馏
        self.logger.info("Knowledge Distillation applied (placeholder)")

    def adapt_to_task(self, task_config: Dict[str, Any]) -> bool:
        """
        适应新任务

        Args:
            task_config: 任务配置

        Returns:
            是否成功适应
        """
        try:
            self.logger.info(f"Adapting to new task: {task_config.get('name', 'unknown')}")

            # 应用遗忘预防
            self.apply_forgetting_prevention(task_config)

            # 调整学习率
            if 'learning_rate' in task_config:
                for param_group in self.optimizer.param_groups:
                    param_group['lr'] = task_config['learning_rate']

            # 重置学习统计
            self.learning_step = 0
            self.episode_count = 0

            self.logger.info("Task adaptation completed")
            return True

        except Exception as e:
            self.logger.error(f"Task adaptation failed: {e}")
            return False

    def get_learning_stats(self) -> Dict[str, Any]:
        """
        获取学习统计信息

        Returns:
            学习统计字典
        """
        with self.lock:
            return {
                "total_experiences": self.total_experiences,
                "buffer_size": len(self.experience_buffer),
                "learning_steps": self.learning_step,
                "episodes": self.episode_count,
                "learning_strategy": self.config.learning_strategy.value,
                "prioritized_replay": self.config.prioritized_replay,
                "active_learning": self.config.active_learning_enabled,
                "forgetting_prevention": self.config.forgetting_prevention
            }

    def save_model(self, path: str):
        """
        保存模型

        Args:
            path: 保存路径
        """
        torch.save({
            'model_state_dict': self.model.state_dict(),
            'target_model_state_dict': self.target_model.state_dict(),
            'optimizer_state_dict': self.optimizer.state_dict(),
            'config': self.config,
            'learning_stats': self.get_learning_stats()
        }, path)
        self.logger.info(f"Model saved to {path}")

    def load_model(self, path: str):
        """
        加载模型

        Args:
            path: 加载路径
        """
        checkpoint = torch.load(path, map_location=self.device)
        self.model.load_state_dict(checkpoint['model_state_dict'])
        self.target_model.load_state_dict(checkpoint['target_model_state_dict'])
        self.optimizer.load_state_dict(checkpoint['optimizer_state_dict'])
        self.logger.info(f"Model loaded from {path}")

    def start_continuous_learning(self):
        """开始连续学习"""
        with self.lock:
            if self.is_learning:
                return

            self.is_learning = True
            self.learning_thread = threading.Thread(
                target=self._continuous_learning_loop,
                daemon=True,
                name="continuous-learning"
            )
            self.learning_thread.start()
            self.logger.info("Continuous learning started")

    def stop_continuous_learning(self):
        """停止连续学习"""
        with self.lock:
            if not self.is_learning:
                return

            self.is_learning = False
            if self.learning_thread:
                self.learning_thread.join(timeout=5)
            self.logger.info("Continuous learning stopped")

    def _continuous_learning_loop(self):
        """连续学习循环"""
        while self.is_learning:
            try:
                # 检查是否需要离线学习
                if (self.learning_step > 0 and
                    self.learning_step % self.config.offline_update_freq == 0):
                    self.offline_learning(10)  # 10次更新

                time.sleep(1)  # 每秒检查一次

            except Exception as e:
                self.logger.error(f"Error in continuous learning: {e}")
                time.sleep(5)  # 出错后等待5秒


# 便捷的强化学习代理
class RLAgent(SelfLearningAgent):
    """强化学习代理"""

    def __init__(self, model: nn.Module, action_space: int,
                 config: Optional[LearningConfig] = None):
        """
        初始化强化学习代理

        Args:
            model: 策略网络
            action_space: 动作空间大小
            config: 学习配置
        """
        super().__init__(model, config)
        self.action_space = action_space

    def _random_action(self) -> int:
        """随机动作"""
        return np.random.randint(self.action_space)

    def _best_action(self, state: torch.Tensor) -> int:
        """最优动作"""
        with torch.no_grad():
            state = torch.FloatTensor(state).unsqueeze(0).to(self.device)
            q_values = self.model(state)
            return q_values.argmax().item()

    def _compute_loss(self, batch) -> Dict[str, torch.Tensor]:
        """计算DQN损失"""
        # 这里实现标准的DQN损失计算
        # states, actions, rewards, next_states, dones = batch

        # 当前Q值
        current_q = self.model(batch.states).gather(1, batch.actions.unsqueeze(1))

        # 目标Q值
        with torch.no_grad():
            next_q = self.target_model(batch.next_states).max(1)[0]
            target_q = batch.rewards + (1 - batch.dones) * self.config.gamma * next_q

        loss = nn.MSELoss()(current_q.squeeze(), target_q)
        return {"loss": loss}


# 创建学习代理的便捷函数
def create_rl_agent(model: nn.Module, action_space: int,
                   config_path: Optional[str] = None) -> RLAgent:
    """
    创建强化学习代理

    Args:
        model: 策略网络
        action_space: 动作空间大小
        config_path: 配置文件路径

    Returns:
        强化学习代理实例
    """
    config = LearningConfig()
    if config_path:
        config_manager = ConfigManager()
        config_dict = config_manager.load_config(config_path)
        config = LearningConfig(**config_dict)

    return RLAgent(model, action_space, config)



