"""
端到端测试
测试完整的四阶段转换流程
"""

import pytest
import asyncio
from pathlib import Path

# 测试需要 browser-use 和相关依赖
pytestmark = pytest.mark.asyncio


class TestE2E:
    """端到端测试类"""
    
    @pytest.fixture
    def test_data_dir(self):
        """测试数据目录"""
        return Path(__file__).parent.parent.parent / "test_data"
    
    async def test_natural_language_to_structured(self):
        """测试：自然语言用例 → 结构化用例"""
        from test_framework.models.test_case import NaturalLanguageCase
        from test_framework.parser.natural_language_parser import NaturalLanguageParser
        from test_framework.utils.llm_factory import LLMFactory
        
        # 创建 LLM 实例
        llm_factory = LLMFactory()
        llm = llm_factory.create_llm()
        
        # 创建解析器
        parser = NaturalLanguageParser(llm=llm)
        
        # 创建自然语言用例
        natural_case = NaturalLanguageCase(
            name="登录测试",
            priority="P0",
            description="测试用户登录功能",
            variables={
                "username": "$name(\"CH\")",
                "password": "$text(10)"
            },
            steps=[
                "访问 https://example.com/login",
                "输入用户名 ${username}",
                "输入密码 ${password}",
                "点击登录按钮"
            ],
            assertions=[
                "页面包含欢迎信息"
            ],
            failure_continue=False
        )
        
        # 转换为结构化用例
        structured_case = await parser.parse_to_structured(natural_case)
        
        # 验证结果
        assert structured_case is not None
        assert structured_case.name == "登录测试"
        assert len(structured_case.steps) > 0
        print(f"✅ 自然语言用例已转换为结构化用例，包含 {len(structured_case.steps)} 个步骤")
    
    async def test_structured_to_precise(self):
        """测试：结构化用例 → 精准用例（已废弃，v3.0架构不再需要）"""
        pytest.skip("已废弃：v3.0架构使用步骤级动态处理，无需提前生成精准用例")
    
    async def test_execution(self):
        """测试：精准用例执行（已废弃，v3.0架构使用ExecutionEngine）"""
        pytest.skip("已废弃：v3.0架构使用ExecutionEngine执行用例，不再使用LayeredExecutor")
    
    async def test_full_pipeline(self):
        """测试：完整流程（自然语言 → 结构化 → 精准 → 执行）"""
        pytest.skip("需要浏览器环境和完整配置，暂跳过")
        
        # 这个测试需要完整的配置和浏览器环境
        # 在实际使用时取消 skip 并配置环境
        pass

