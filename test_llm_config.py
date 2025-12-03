#!/usr/bin/env python3
"""
测试脚本：验证LLM配置是否正确
"""

import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from test_framework.utils.llm_factory import LLMFactory

def test_llm_factory():
    """测试LLM工厂能否成功创建LLM实例"""
    print("=== 测试LLM配置 ===")
    
    try:
        factory = LLMFactory(configs_dir="configs")
        print("✅ LLM工厂初始化成功")
        
        # 测试创建默认LLM实例（应该优先使用qwen）
        print("\n尝试创建默认LLM实例（优先qwen）...")
        llm = factory.create_default_llm()
        print("✅ 默认LLM实例创建成功")
        print(f"  实例类型: {type(llm).__name__}")
        
        # 测试创建特定提供商的LLM实例
        print("\n尝试创建qwen LLM实例...")
        qwen_llm = factory.create_llm(provider="qwen")
        print("✅ qwen LLM实例创建成功")
        
        print("\n尝试创建deepseek LLM实例...")
        deepseek_llm = factory.create_llm(provider="deepseek")
        print("✅ deepseek LLM实例创建成功")
        
        print("\n尝试创建openai LLM实例...")
        openai_llm = factory.create_llm(provider="openai")
        print("✅ openai LLM实例创建成功")
        
        print("\n=== 所有测试通过！LLM配置正确 ===")
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    test_llm_factory()
