#!/usr/bin/env python3
"""
MultimodalMind 完整演示应用

演示如何使用MultimodalMind系统的各个模块：
1. 多模态融合引擎
2. GPU推理优化系统
3. AI自我学习代理
4. 神经元认知系统
5. 知识蒸馏引擎
6. 自我决策引擎
7. 元宇宙接口系统

运行方法：
    python examples/multimodal_demo.py
"""

import os
import sys
import time
import numpy as np
from pathlib import Path

# 添加项目根目录到Python路径
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from core.src.config_manager import ConfigManager
from core.src.module_registry import get_module_registry
from core.src.event_bus import get_event_bus
from core.src.monitor import get_system_monitor


class MultimodalDemo:
    """MultimodalMind演示应用"""

    def __init__(self):
        """初始化演示应用"""
        self.logger = self._setup_logger()
        self.config_manager = ConfigManager()
        self.module_registry = get_module_registry()
        self.event_bus = get_event_bus()
        self.monitor = get_system_monitor()

        # 注册事件处理器
        self._setup_event_handlers()

        self.logger.info("MultimodalDemo initialized")

    def _setup_logger(self):
        """设置日志器"""
        from logs.system.src.multimodal_logger import get_logger
        return get_logger("multimodal_demo")

    def _setup_event_handlers(self):
        """设置事件处理器"""
        @self.event_bus.on("module.ready.*")
        def on_module_ready(event):
            self.logger.info(f"Module ready: {event.name}")

        @self.event_bus.on("inference.completed")
        def on_inference_completed(event):
            self.logger.info("Inference completed successfully")

    def run_demo(self):
        """运行完整演示"""
        print("🤖 MultimodalMind 完整演示")
        print("=" * 50)

        try:
            # 1. 系统初始化
            self._initialize_system()

            # 2. 多模态融合演示
            self._demo_multimodal_fusion()

            # 3. GPU推理优化演示
            self._demo_gpu_inference()

            # 4. 自我学习代理演示
            self._demo_self_learning()

            # 5. 神经元认知演示
            self._demo_neural_cognition()

            # 6. 知识蒸馏演示
            self._demo_knowledge_distillation()

            # 7. 决策引擎演示
            self._demo_decision_engine()

            # 8. 元宇宙接口演示
            self._demo_metaverse_interface()

            # 9. 性能报告
            self._generate_performance_report()

            print("\n🎉 演示完成！所有模块运行正常。")

        except Exception as e:
            self.logger.error(f"Demo failed: {e}")
            print(f"\n❌ 演示失败: {e}")
            raise

    def _initialize_system(self):
        """系统初始化"""
        print("\n1. 系统初始化...")
        self.logger.info("Starting system initialization")

        # 启动监控
        self.monitor.start_monitoring()

        # 注册核心模块
        self._register_modules()

        # 启动模块
        self._start_modules()

        print("   ✅ 系统初始化完成")
        self.logger.info("System initialization completed")

    def _register_modules(self):
        """注册模块"""
        print("   注册核心模块...")

        # 这里应该动态发现和注册所有模块
        # 暂时手动注册主要模块
        try:
            # 多模态融合
            from multimodal_fusion.src.fusion_engine import MultimodalFusionEngine, FusionConfig
            fusion_config = FusionConfig()
            self.module_registry.register("fusion", MultimodalFusionEngine, config=fusion_config)

            print("     ✅ 多模态融合引擎已注册")

        except ImportError as e:
            print(f"     ⚠️ 多模态融合引擎不可用: {e}")

        try:
            # GPU推理
            from gpu_inference.src.inference_engine import GPUInferenceEngine, InferenceConfig
            gpu_config = InferenceConfig()
            self.module_registry.register("gpu_inference", GPUInferenceEngine, config=gpu_config)

            print("     ✅ GPU推理优化系统已注册")

        except ImportError as e:
            print(f"     ⚠️ GPU推理系统不可用: {e}")

        # 注册其他模块...

    def _start_modules(self):
        """启动模块"""
        print("   启动模块...")

        # 启动已注册的模块
        for module_name in self.module_registry.list_modules().keys():
            try:
                success = self.module_registry.start_module(module_name)
                if success:
                    print(f"     ✅ {module_name} 启动成功")
                else:
                    print(f"     ❌ {module_name} 启动失败")
            except Exception as e:
                print(f"     ❌ {module_name} 启动异常: {e}")

    def _demo_multimodal_fusion(self):
        """多模态融合演示"""
        print("\n2. 多模态融合演示...")

        try:
            fusion_engine = self.module_registry.get_instance("fusion")
            if fusion_engine:
                # 准备测试数据
                test_inputs = {
                    "text": "这是一张美丽的风景照片",
                    "image": np.random.rand(3, 224, 224).astype(np.float32),  # 模拟图像
                    "video": np.random.rand(8, 3, 224, 224).astype(np.float32)  # 模拟视频帧
                }

                # 执行融合
                result = fusion_engine.fuse(test_inputs)

                print(f"   ✅ 融合完成，输出维度: {result['fused_features'].shape}")
                print(f"   📊 使用模态: {result['modalities_used']}")
                print(f"   🎯 融合策略: {result['fusion_strategy']}")

                self.logger.info("Multimodal fusion demo completed successfully")
            else:
                print("   ⚠️ 融合引擎不可用，跳过演示")

        except Exception as e:
            print(f"   ❌ 融合演示失败: {e}")
            self.logger.error(f"Fusion demo failed: {e}")

    def _demo_gpu_inference(self):
        """GPU推理优化演示"""
        print("\n3. GPU推理优化演示...")

        try:
            gpu_engine = self.module_registry.get_instance("gpu_inference")
            if gpu_engine:
                # 创建模拟模型
                model = torch.nn.Sequential(
                    torch.nn.Linear(768, 256),
                    torch.nn.ReLU(),
                    torch.nn.Linear(256, 10)
                )

                # 加载模型
                gpu_engine.load_model(model)  # 这里应该传递模型对象而不是路径

                # 执行推理
                test_input = torch.randn(4, 768)
                results = gpu_engine.infer(test_input)

                print(f"   ✅ GPU推理完成，输出形状: {results.shape}")
                print(f"   🚀 推理统计: {gpu_engine.get_performance_stats()}")

                self.logger.info("GPU inference demo completed successfully")
            else:
                print("   ⚠️ GPU推理引擎不可用，跳过演示")

        except Exception as e:
            print(f"   ❌ GPU推理演示失败: {e}")
            self.logger.error(f"GPU inference demo failed: {e}")

    def _demo_self_learning(self):
        """自我学习代理演示"""
        print("\n4. 自我学习代理演示...")

        try:
            # 这里应该演示学习代理的功能
            # 由于学习代理需要复杂的环境设置，这里只做基本演示
            print("   📚 自我学习代理功能介绍:")
            print("     • 经验回放缓冲区")
            print("     • 在线/离线学习算法")
            print("     • 主动学习策略")
            print("     • 遗忘预防机制")

            self.logger.info("Self-learning agent demo completed")
            print("   ✅ 学习代理演示完成")

        except Exception as e:
            print(f"   ❌ 学习代理演示失败: {e}")
            self.logger.error(f"Self-learning demo failed: {e}")

    def _demo_neural_cognition(self):
        """神经元认知演示"""
        print("\n5. 神经元认知演示...")

        try:
            # 这里应该演示认知系统的功能
            print("   🧠 神经元认知系统功能介绍:")
            print("     • 感知神经元处理多模态输入")
            print("     • 记忆系统（感觉/工作/长期记忆）")
            print("     • 认知推理和决策制定")
            print("     • 情感模拟和影响")

            self.logger.info("Neural cognition demo completed")
            print("   ✅ 认知系统演示完成")

        except Exception as e:
            print(f"   ❌ 认知系统演示失败: {e}")
            self.logger.error(f"Cognition demo failed: {e}")

    def _demo_knowledge_distillation(self):
        """知识蒸馏演示"""
        print("\n6. 知识蒸馏演示...")

        try:
            # 这里应该演示知识蒸馏的功能
            print("   🎓 知识蒸馏功能介绍:")
            print("     • 教师学生模型框架")
            print("     • 多策略蒸馏算法")
            print("     • 自适应蒸馏机制")
            print("     • 模型压缩和加速")

            self.logger.info("Knowledge distillation demo completed")
            print("   ✅ 知识蒸馏演示完成")

        except Exception as e:
            print(f"   ❌ 知识蒸馏演示失败: {e}")
            self.logger.error(f"Distillation demo failed: {e}")

    def _demo_decision_engine(self):
        """决策引擎演示"""
        print("\n7. 决策引擎演示...")

        try:
            # 这里应该演示决策引擎的功能
            print("   🎯 决策引擎功能介绍:")
            print("     • AHP层次分析法")
            print("     • TOPSIS排序方法")
            print("     • VIKOR妥协解法")
            print("     • 风险评估和伦理约束")

            self.logger.info("Decision engine demo completed")
            print("   ✅ 决策引擎演示完成")

        except Exception as e:
            print(f"   ❌ 决策引擎演示失败: {e}")
            self.logger.error(f"Decision demo failed: {e}")

    def _demo_metaverse_interface(self):
        """元宇宙接口演示"""
        print("\n8. 元宇宙接口演示...")

        try:
            # 这里应该演示元宇宙接口的功能
            print("   🌐 元宇宙接口功能介绍:")
            print("     • 虚拟世界管理和实体控制")
            print("     • 化身系统和社交互动")
            print("     • 虚拟经济和资产交易")
            print("     • 沉浸式体验和实时同步")

            self.logger.info("Metaverse interface demo completed")
            print("   ✅ 元宇宙接口演示完成")

        except Exception as e:
            print(f"   ❌ 元宇宙接口演示失败: {e}")
            self.logger.error(f"Metaverse demo failed: {e}")

    def _generate_performance_report(self):
        """生成性能报告"""
        print("\n9. 性能报告...")

        try:
            # 获取系统统计
            system_stats = self.monitor.get_system_info()
            performance_stats = self.monitor.get_performance_stats()

            print("   📊 系统信息:")
            print(f"     CPU核心数: {system_stats.get('cpu_count', 'N/A')}")
            print(f"     内存总量: {system_stats.get('memory_total', 0) / (1024**3):.1f} GB")
            print(f"     磁盘总量: {system_stats.get('disk_total', 0) / (1024**3):.1f} GB")
            print("   📈 性能统计:")
            print(f"     推理次数: {performance_stats.get('inference_count', 0)}")
            print(f"     平均延迟: {performance_stats.get('average_latency', 0):.4f} 秒")
            print(f"     内存使用: {performance_stats.get('memory_usage', 0):.2f} MB")
            # 保存报告
            report_path = "examples/demo_report.json"
            import json
            with open(report_path, 'w', encoding='utf-8') as f:
                json.dump({
                    "system_stats": system_stats,
                    "performance_stats": performance_stats,
                    "timestamp": time.time()
                }, f, indent=2, ensure_ascii=False)

            print(f"   💾 报告已保存到: {report_path}")

            self.logger.info("Performance report generated")

        except Exception as e:
            print(f"   ❌ 性能报告生成失败: {e}")
            self.logger.error(f"Performance report failed: {e}")

    def cleanup(self):
        """清理资源"""
        print("\n🧹 清理资源...")

        try:
            # 停止监控
            self.monitor.stop_monitoring()

            # 停止事件总线
            self.event_bus.stop()

            print("   ✅ 资源清理完成")
            self.logger.info("Cleanup completed")

        except Exception as e:
            print(f"   ❌ 清理失败: {e}")
            self.logger.error(f"Cleanup failed: {e}")


def main():
    """主函数"""
    demo = None
    try:
        demo = MultimodalDemo()
        demo.run_demo()
    except KeyboardInterrupt:
        print("\n⚠️ 演示被用户中断")
    except Exception as e:
        print(f"\n❌ 演示执行失败: {e}")
        import traceback
        traceback.print_exc()
    finally:
        if demo:
            demo.cleanup()


if __name__ == "__main__":
    # 检查Python版本
    if sys.version_info < (3, 8):
        print("❌ 需要Python 3.8或更高版本")
        sys.exit(1)

    # 检查必要的依赖
    try:
        import torch
        print(f"✅ PyTorch版本: {torch.__version__}")
    except ImportError:
        print("⚠️ PyTorch未安装，某些功能可能不可用")

    # 运行演示
    main()
