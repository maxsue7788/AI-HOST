# 经验缓冲区
"""
MultimodalMind 经验缓冲区实现

提供高效的经验存储和管理：
- 标准经验回放缓冲区
- 优先级经验回放缓冲区
- 经验压缩和采样
- 线程安全的操作
"""

import numpy as np
import random
from typing import Any, List, Tuple, Optional, NamedTuple
import threading
from abc import ABC, abstractmethod


class Experience(NamedTuple):
    """经验元组"""
    state: Any
    action: Any
    reward: float
    next_state: Any
    done: bool
    priority: Optional[float] = None


class ExperienceBuffer(ABC):
    """经验缓冲区基类"""

    def __init__(self, capacity: int):
        """
        初始化经验缓冲区

        Args:
            capacity: 缓冲区容量
        """
        self.capacity = capacity
        self.buffer: List[Experience] = []
        self.lock = threading.RLock()

    def __len__(self) -> int:
        """获取缓冲区大小"""
        with self.lock:
            return len(self.buffer)

    def __getitem__(self, index: int) -> Experience:
        """获取指定索引的经验"""
        with self.lock:
            return self.buffer[index]

    def __iter__(self):
        """迭代器"""
        with self.lock:
            return iter(self.buffer.copy())

    @abstractmethod
    def add(self, state: Any, action: Any, reward: float,
            next_state: Any, done: bool, priority: Optional[float] = None):
        """
        添加经验

        Args:
            state: 当前状态
            action: 执行动作
            reward: 奖励
            next_state: 下一状态
            done: 是否结束
            priority: 优先级
        """
        pass

    @abstractmethod
    def sample(self, batch_size: int) -> Any:
        """
        采样经验批次

        Args:
            batch_size: 批次大小

        Returns:
            采样结果
        """
        pass

    def clear(self):
        """清空缓冲区"""
        with self.lock:
            self.buffer.clear()

    def is_full(self) -> bool:
        """检查缓冲区是否已满"""
        with self.lock:
            return len(self.buffer) >= self.capacity


class StandardExperienceBuffer(ExperienceBuffer):
    """标准经验缓冲区"""

    def add(self, state: Any, action: Any, reward: float,
            next_state: Any, done: bool, priority: Optional[float] = None):
        """
        添加经验到缓冲区

        Args:
            state: 当前状态
            action: 执行动作
            reward: 奖励
            next_state: 下一状态
            done: 是否结束
            priority: 优先级（忽略）
        """
        experience = Experience(state, action, reward, next_state, done, priority)

        with self.lock:
            if len(self.buffer) >= self.capacity:
                self.buffer.pop(0)  # 移除最旧的经验
            self.buffer.append(experience)

    def sample(self, batch_size: int) -> Tuple[List[Any], List[Any], List[float], List[Any], List[bool]]:
        """
        随机采样经验批次

        Args:
            batch_size: 批次大小

        Returns:
            (states, actions, rewards, next_states, dones)元组
        """
        with self.lock:
            if len(self.buffer) < batch_size:
                raise ValueError(f"Buffer size {len(self.buffer)} is less than batch size {batch_size}")

            # 随机采样
            indices = random.sample(range(len(self.buffer)), batch_size)
            batch = [self.buffer[i] for i in indices]

        # 解包批次
        states = [exp.state for exp in batch]
        actions = [exp.action for exp in batch]
        rewards = [exp.reward for exp in batch]
        next_states = [exp.next_state for exp in batch]
        dones = [exp.done for exp in batch]

        return states, actions, rewards, next_states, dones


class PrioritizedExperienceBuffer(ExperienceBuffer):
    """优先级经验缓冲区"""

    def __init__(self, capacity: int, alpha: float = 0.6, beta: float = 0.4, beta_increment: float = 0.001):
        """
        初始化优先级经验缓冲区

        Args:
            capacity: 缓冲区容量
            alpha: 优先级指数 (0-1, 越高越重视高优先级样本)
            beta: 重要性采样权重 (0-1)
            beta_increment: beta递增步长
        """
        super().__init__(capacity)
        self.alpha = alpha
        self.beta = beta
        self.beta_increment = beta_increment
        self.priorities = np.zeros(capacity, dtype=np.float32)
        self.position = 0
        self.max_priority = 1.0

    def add(self, state: Any, action: Any, reward: float,
            next_state: Any, done: bool, priority: Optional[float] = None):
        """
        添加经验到缓冲区

        Args:
            state: 当前状态
            action: 执行动作
            reward: 奖励
            next_state: 下一状态
            done: 是否结束
            priority: 优先级
        """
        experience = Experience(state, action, reward, next_state, done, priority)

        with self.lock:
            if len(self.buffer) < self.capacity:
                self.buffer.append(experience)
            else:
                self.buffer[self.position] = experience

            # 设置优先级
            priority_value = priority if priority is not None else self.max_priority
            self.priorities[self.position] = priority_value

            self.position = (self.position + 1) % self.capacity

    def sample(self, batch_size: int) -> Tuple[List[Any], List[Any], List[float], List[Any], List[bool], np.ndarray, List[int]]:
        """
        按优先级采样经验批次

        Args:
            batch_size: 批次大小

        Returns:
            (states, actions, rewards, next_states, dones, weights, indices)元组
        """
        with self.lock:
            if len(self.buffer) < batch_size:
                raise ValueError(f"Buffer size {len(self.buffer)} is less than batch size {batch_size}")

            # 计算采样概率
            priorities = self.priorities[:len(self.buffer)]
            scaled_priorities = priorities ** self.alpha
            sampling_probabilities = scaled_priorities / scaled_priorities.sum()

            # 按概率采样
            indices = np.random.choice(
                len(self.buffer),
                size=batch_size,
                p=sampling_probabilities
            )

            # 计算重要性采样权重
            weights = (len(self.buffer) * sampling_probabilities[indices]) ** (-self.beta)
            weights = weights / weights.max()  # 归一化

            # 更新beta
            self.beta = min(1.0, self.beta + self.beta_increment)

            batch = [self.buffer[i] for i in indices]

        # 解包批次
        states = [exp.state for exp in batch]
        actions = [exp.action for exp in batch]
        rewards = [exp.reward for exp in batch]
        next_states = [exp.next_state for exp in batch]
        dones = [exp.done for exp in batch]

        return states, actions, rewards, next_states, dones, weights, indices

    def update_priorities(self, indices: List[int], priorities: List[float]):
        """
        更新经验优先级

        Args:
            indices: 经验索引列表
            priorities: 新优先级列表
        """
        with self.lock:
            for idx, priority in zip(indices, priorities):
                self.priorities[idx] = priority
                self.max_priority = max(self.max_priority, priority)


class CompressedExperienceBuffer(ExperienceBuffer):
    """压缩经验缓冲区"""

    def __init__(self, capacity: int, compression_threshold: float = 0.8):
        """
        初始化压缩经验缓冲区

        Args:
            capacity: 缓冲区容量
            compression_threshold: 压缩阈值 (缓冲区使用率)
        """
        super().__init__(capacity)
        self.compression_threshold = compression_threshold
        self.compressed = False

    def add(self, state: Any, action: Any, reward: float,
            next_state: Any, done: bool, priority: Optional[float] = None):
        """
        添加经验（带压缩）

        Args:
            state: 当前状态
            action: 执行动作
            reward: 奖励
            next_state: 下一状态
            done: 是否结束
            priority: 优先级
        """
        experience = Experience(state, action, reward, next_state, done, priority)

        with self.lock:
            if len(self.buffer) >= self.capacity:
                # 检查是否需要压缩
                if len(self.buffer) / self.capacity >= self.compression_threshold:
                    self._compress_similar_experiences()
                    self.compressed = True

                if len(self.buffer) >= self.capacity:
                    self.buffer.pop(0)  # 移除最旧的经验

            self.buffer.append(experience)

    def _compress_similar_experiences(self):
        """压缩相似经验"""
        # 简单的相似性检查和合并
        # 这里可以实现更复杂的聚类和压缩算法

        if len(self.buffer) < 2:
            return

        # 按状态相似性分组（简化实现）
        compressed_buffer = []
        used_indices = set()

        for i, exp1 in enumerate(self.buffer):
            if i in used_indices:
                continue

            similar_exps = [exp1]

            # 查找相似经验
            for j, exp2 in enumerate(self.buffer[i+1:], i+1):
                if j in used_indices:
                    continue

                # 简单的相似性检查
                if self._experiences_similar(exp1, exp2):
                    similar_exps.append(exp2)
                    used_indices.add(j)

            # 合并相似经验
            if len(similar_exps) > 1:
                merged_exp = self._merge_experiences(similar_exps)
                compressed_buffer.append(merged_exp)
            else:
                compressed_buffer.append(exp1)

            used_indices.add(i)

        self.buffer = compressed_buffer

    def _experiences_similar(self, exp1: Experience, exp2: Experience) -> bool:
        """检查经验是否相似"""
        # 简化实现：检查状态和动作是否相同
        return (
            np.array_equal(exp1.state, exp2.state) and
            exp1.action == exp2.action
        )

    def _merge_experiences(self, experiences: List[Experience]) -> Experience:
        """合并相似经验"""
        # 取平均奖励
        avg_reward = sum(exp.reward for exp in experiences) / len(experiences)

        # 取第一个经验作为代表
        representative = experiences[0]

        return Experience(
            state=representative.state,
            action=representative.action,
            reward=avg_reward,
            next_state=representative.next_state,
            done=representative.done,
            priority=max(exp.priority or 0 for exp in experiences)
        )

    def sample(self, batch_size: int) -> Tuple[List[Any], List[Any], List[float], List[Any], List[bool]]:
        """
        采样经验批次

        Args:
            batch_size: 批次大小

        Returns:
            (states, actions, rewards, next_states, dones)元组
        """
        # 使用标准采样
        with self.lock:
            if len(self.buffer) < batch_size:
                raise ValueError(f"Buffer size {len(self.buffer)} is less than batch size {batch_size}")

            indices = random.sample(range(len(self.buffer)), batch_size)
            batch = [self.buffer[i] for i in indices]

        # 解包批次
        states = [exp.state for exp in batch]
        actions = [exp.action for exp in batch]
        rewards = [exp.reward for exp in batch]
        next_states = [exp.next_state for exp in batch]
        dones = [exp.done for exp in batch]

        return states, actions, rewards, next_states, dones


# 便捷的缓冲区创建函数
def create_experience_buffer(capacity: int, prioritized: bool = False,
                           alpha: float = 0.6, beta: float = 0.4) -> ExperienceBuffer:
    """
    创建经验缓冲区

    Args:
        capacity: 容量
        prioritized: 是否使用优先级
        alpha: 优先级指数
        beta: 重要性采样权重

    Returns:
        经验缓冲区实例
    """
    if prioritized:
        return PrioritizedExperienceBuffer(capacity, alpha, beta)
    else:
        return StandardExperienceBuffer(capacity)


def create_compressed_buffer(capacity: int, compression_threshold: float = 0.8) -> CompressedExperienceBuffer:
    """
    创建压缩经验缓冲区

    Args:
        capacity: 容量
        compression_threshold: 压缩阈值

    Returns:
        压缩经验缓冲区实例
    """
    return CompressedExperienceBuffer(capacity, compression_threshold)



