#!/usr/bin/env python3
"""
知识蒸馏简化版演示

展示如何使用简化的知识蒸馏器进行一键模型压缩
"""

import torch
import torch.nn as nn
import sys
import os

# 添加项目路径
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from knowledge_distillation.src.distillation_engine import SimpleKnowledgeDistiller


def create_teacher_model():
    """创建一个较大的教师模型"""
    return nn.Sequential(
        nn.Linear(784, 1024),
        nn.ReLU(),
        nn.Linear(1024, 512),
        nn.ReLU(),
        nn.Linear(512, 256),
        nn.ReLU(),
        nn.Linear(256, 10)
    )


def create_student_model():
    """创建一个较小的学生模型"""
    return nn.Sequential(
        nn.Linear(784, 128),
        nn.ReLU(),
        nn.Linear(128, 64),
        nn.ReLU(),
        nn.Linear(64, 10)
    )


def create_dummy_data(num_samples=1000):
    """创建模拟训练数据"""
    # MNIST-like 数据：28x28=784 维输入，10个类别
    inputs = torch.randn(num_samples, 784)
    targets = torch.randint(0, 10, (num_samples,))
    return inputs, targets


def main():
    """主演示函数"""
    print("🚀 知识蒸馏简化版演示")
    print("=" * 50)

    # 1. 创建模型
    print("\n1. 创建教师和学生模型...")
    teacher = create_teacher_model()
    student = create_student_model()

    teacher_params = sum(p.numel() for p in teacher.parameters())
    student_params = sum(p.numel() for p in student.parameters())

    print(f"   教师模型参数: {teacher_params:,}")
    print(f"   学生模型参数: {student_params:,}")
    print(f"   理论压缩倍数: {teacher_params / student_params:.1f}x")
    # 2. 创建训练数据
    print("\n2. 准备训练数据...")
    train_inputs, train_targets = create_dummy_data(1000)
    test_inputs, test_targets = create_dummy_data(200)
    train_data = (train_inputs, train_targets)
    test_data = (test_inputs, test_targets)
    print(f"   训练样本: {len(train_inputs)}")
    print(f"   测试样本: {len(test_inputs)}")

    # 3. 创建蒸馏器
    print("\n3. 初始化知识蒸馏器...")
    distiller = SimpleKnowledgeDistiller(
        temperature=2.0,  # 蒸馏温度
        alpha=0.5,        # 蒸馏损失权重
        load_balance=True # 启用负载平衡
    )

    # 4. 执行蒸馏
    print("\n4. 开始知识蒸馏...")
    distilled_student = distiller.distill(
        teacher=teacher,
        student=student,
        train_data=train_data,
        epochs=3,      # 训练轮数
        lr=1e-3        # 学习率
    )

    print("   ✅ 蒸馏完成！")

    # 5. 评估结果
    print("\n5. 评估压缩效果...")
    results = distiller.evaluate_compression(teacher, distilled_student, test_data)

    print("   📊 评估结果:")
    print(f"     教师准确率: {results['teacher_accuracy']:.1%}")
    print(f"     学生准确率: {results['student_accuracy']:.1%}")
    print(f"     准确率保持率: {results['accuracy_retention']:.1%}")
    print(f"     实际压缩倍数: {results['compression_ratio']:.1f}x")
    # 6. 演示负载平衡
    print("\n6. 负载平衡状态...")
    print(f"   可用设备: {distiller.devices}")
    if len(distiller.devices) > 1:
        print("   ✅ 多设备负载平衡已启用")
        print("   📈 训练批次将自动分配到不同设备")
    else:
        print("   ⚠️ 仅检测到单个设备，负载平衡功能受限")

    print("\n🎉 知识蒸馏演示完成！")
    print("\n💡 使用建议:")
    print("   • 对于大型模型，启用load_balance=True以利用多GPU")
    print("   • temperature参数控制知识转移的软化程度")
    print("   • alpha参数平衡蒸馏损失和硬标签损失的权重")
    print("   • 可以通过调整epochs和lr来优化训练效果")


if __name__ == "__main__":
    main()
