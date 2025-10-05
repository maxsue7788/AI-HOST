#!/usr/bin/env python3
"""
MultimodalMind GUI启动脚本

运行鸿蒙风格的现代化Web界面
"""

import subprocess
import sys
import os
from pathlib import Path

def check_dependencies():
    """检查依赖是否已安装"""
    try:
        import streamlit
        print("✅ Streamlit 已安装")
    except ImportError:
        print("❌ Streamlit 未安装，请运行: pip install -r gui/requirements.txt")
        return False

    try:
        import pandas
        import numpy
        print("✅ 基础依赖已安装")
    except ImportError:
        print("❌ 基础依赖未安装")
        return False

    return True

def start_gui():
    """启动GUI界面"""
    print("🚀 启动 MultimodalMind 鸿蒙风格GUI界面...")
    print("=" * 60)
    print("📱 界面特色:")
    print("   • 参考华为鸿蒙系统设计理念")
    print("   • 流畅动画和现代化UI")
    print("   • 卡片式布局和渐变背景")
    print("   • 响应式设计，支持多设备")
    print("=" * 60)

    # 获取GUI应用路径
    gui_dir = Path(__file__).parent
    app_path = gui_dir / "app.py"

    if not app_path.exists():
        print(f"❌ GUI应用文件不存在: {app_path}")
        return

    # 启动Streamlit应用
    try:
        cmd = [
            sys.executable, "-m", "streamlit", "run",
            str(app_path),
            "--server.headless", "true",
            "--server.address", "127.0.0.1",
            "--server.port", "8501",
            "--theme.base", "light"
        ]

        print("🌐 正在启动Web服务器...")
        print("📋 访问地址: http://localhost:8501")
        print("⚠️  按 Ctrl+C 停止服务器")
        print()

        subprocess.run(cmd)

    except KeyboardInterrupt:
        print("\n👋 GUI界面已停止")
    except Exception as e:
        print(f"❌ 启动失败: {e}")

def main():
    """主函数"""
    print("🤖 MultimodalMind - 鸿蒙风格GUI界面")
    print()

    # 检查依赖
    if not check_dependencies():
        print("\n💡 安装依赖命令:")
        print("   pip install -r gui/requirements.txt")
        return

    print()
    start_gui()

if __name__ == "__main__":
    main()



