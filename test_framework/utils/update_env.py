#!/usr/bin/env python3
"""
更新 .env 文件的脚本
从 configs/ai_config.json 读取配置并更新到 .env 文件
"""

import sys
import os
from pathlib import Path

# 添加项目根目录到路径
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

# 直接导入 env_manager，避免通过 __init__.py（会导入 browser_use）
import importlib.util
spec = importlib.util.spec_from_file_location(
    "env_manager",
    project_root / "test_framework" / "utils" / "env_manager.py"
)
if spec is None or spec.loader is None:
    raise ImportError("无法加载 env_manager 模块")
env_manager_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(env_manager_module)
EnvManager = env_manager_module.EnvManager


def main():
    """主函数"""
    print("正在更新 .env 文件...")
    
    # 创建环境变量管理器
    manager = EnvManager(env_file=project_root / ".env", configs_dir=project_root / "configs")
    
    # 更新 .env 文件，优先使用 qwen
    success = manager.update_env_from_config(priority_provider="qwen")
    
    if success:
        print("✅ .env 文件已成功更新，优先使用 qwen 模型")
        print(f"   配置文件位置: {project_root / 'configs' / 'ai_config.json'}")
        print(f"   .env 文件位置: {project_root / '.env'}")
    else:
        print("❌ 更新 .env 文件失败")
        sys.exit(1)


if __name__ == "__main__":
    main()

