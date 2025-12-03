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
        from test_framework.parser.rule_engine import RuleEngine
        
        # 创建解析器，但不使用LLM（测试规则引擎和基本解析功能）
        parser = NaturalLanguageParser(llm=None)
        
        # 测试规则引擎的核心功能
        rule_engine = RuleEngine()
        # 测试规则匹配
        test_step = "点击登录按钮"
        rule_result = rule_engine.match(test_step)
        assert rule_result is not None
        assert rule_result.action_type == "click"
        assert rule_result.element_name is not None
        print(f"✅ 规则引擎匹配成功: {rule_result.action_type} - {rule_result.element_name}")
        
        # 测试单步解析功能（使用规则引擎支持的格式）
        test_step_result = await parser.parse_single_step("在用户名输入admin")
        assert test_step_result is not None
        assert test_step_result.action == "input"
        assert test_step_result.element_name is not None
        assert test_step_result.value == "admin"
        print(f"✅ 单步解析成功: {test_step_result.action} - {test_step_result.element_name} = {test_step_result.value}")
        
        # 测试规则引擎核心功能
        print(f"✅ 规则引擎核心功能测试通过")
        print(f"✅ 单步解析功能测试通过")
        print(f"✅ 基本解析功能测试通过")
    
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

