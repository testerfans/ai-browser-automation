"""
自然语言解析器单元测试
测试自然语言到结构化步骤的转换、规则引擎集成和断言解析等功能
"""

import pytest
from test_framework.parser.natural_language_parser import NaturalLanguageParser
from test_framework.parser.rule_engine import RuleEngine
from test_framework.models.test_case import TestStep, Assertion, AssertionType


class TestNaturalLanguageParser:
    """自然语言解析器测试类"""
    
    def test_parser_initialization(self):
        """测试自然语言解析器初始化"""
        # 初始化解析器，不使用LLM
        parser = NaturalLanguageParser(llm=None)
        assert parser is not None
        assert parser.rule_engine is not None
        assert isinstance(parser.rule_engine, RuleEngine)
    
    @pytest.mark.asyncio
    async def test_parse_single_step_with_rules(self):
        """测试使用规则引擎解析单步自然语言"""
        parser = NaturalLanguageParser(llm=None)
        
        # 测试点击操作
        step = await parser.parse_single_step("点击登录按钮")
        assert isinstance(step, TestStep)
        assert step.action == "click"
        assert step.element_name is not None
        assert step.confidence > 0.0
        print(f"✅ 点击操作解析成功: {step.action} - {step.element_name}")
        
        # 测试输入操作
        step = await parser.parse_single_step("在用户名输入admin")
        assert isinstance(step, TestStep)
        assert step.action == "input"
        assert step.element_name is not None
        assert step.value == "admin"
        assert step.confidence > 0.0
        print(f"✅ 输入操作解析成功: {step.action} - {step.element_name} = {step.value}")
        
        # 测试导航操作
        step = await parser.parse_single_step("访问 https://example.com")
        assert isinstance(step, TestStep)
        assert step.action == "navigate"
        assert step.url is not None
        assert step.confidence > 0.0
        print(f"✅ 导航操作解析成功: {step.action} - {step.url}")
        
        # 测试选择操作
        step = await parser.parse_single_step("选择下拉框选项")
        assert isinstance(step, TestStep)
        assert step.action == "select"
        assert step.element_name is not None
        assert step.confidence > 0.0
        print(f"✅ 选择操作解析成功: {step.action} - {step.element_name}")
        
        # 测试搜索操作
        step = await parser.parse_single_step("搜索关键词")
        assert isinstance(step, TestStep)
        assert step.action == "search"
        assert step.value is not None
        assert step.confidence > 0.0
        print(f"✅ 搜索操作解析成功: {step.action} - {step.value}")
        
        # 测试返回操作
        step = await parser.parse_single_step("返回上一页")
        assert isinstance(step, TestStep)
        assert step.action == "go_back"
        assert step.confidence > 0.0
        print(f"✅ 返回操作解析成功: {step.action}")
    
    def test_parse_assertion(self):
        """测试解析断言文本"""
        parser = NaturalLanguageParser(llm=None)
        
        # 测试页面包含文本断言
        assertion = parser._parse_assertion("页面包含登录成功")
        assert isinstance(assertion, Assertion)
        assert assertion.type == AssertionType.TEXT_CONTAINS
        assert assertion.element == "页面"
        assert assertion.expected == "登录成功"
        print(f"✅ 页面包含文本断言解析成功: {assertion.type} - {assertion.expected}")
        
        # 测试URL断言
        assertion = parser._parse_assertion("URL包含dashboard")
        assert isinstance(assertion, Assertion)
        assert assertion.type == AssertionType.TO_HAVE_URL
        assert assertion.element == "页面"
        assert assertion.expected == "dashboard"
        print(f"✅ URL断言解析成功: {assertion.type} - {assertion.expected}")
        
        # 测试标题断言
        assertion = parser._parse_assertion("标题为首页")
        assert isinstance(assertion, Assertion)
        assert assertion.type == AssertionType.TO_HAVE_TITLE
        assert assertion.element == "页面"
        assert assertion.expected == "首页"
        print(f"✅ 标题断言解析成功: {assertion.type} - {assertion.expected}")
        
        # 测试可见性断言
        assertion = parser._parse_assertion("登录按钮可见")
        assert isinstance(assertion, Assertion)
        assert assertion.type == AssertionType.TO_BE_VISIBLE
        assert assertion.element == "登录按钮"
        print(f"✅ 可见性断言解析成功: {assertion.type} - {assertion.element}")
        
        # 测试负面断言
        assertion = parser._parse_assertion("无法登录")
        assert isinstance(assertion, Assertion)
        assert assertion.type == AssertionType.TEXT_CONTAINS
        assert assertion.element == "页面"
        assert assertion.expected is not None
        print(f"✅ 负面断言解析成功: {assertion.type} - {assertion.expected}")
    
    def test_parse_assertion_with_quotes(self):
        """测试解析带引号的断言文本"""
        parser = NaturalLanguageParser(llm=None)
        
        # 测试英文引号
        assertion = parser._parse_assertion('页面包含"登录成功"')
        assert isinstance(assertion, Assertion)
        assert assertion.expected == "登录成功"
        
        # 测试中文引号
        assertion = parser._parse_assertion('页面包含"登录成功"')
        assert isinstance(assertion, Assertion)
        assert assertion.expected == "登录成功"
    
    def test_parse_assertion_no_match(self):
        """测试解析无法匹配的断言文本"""
        parser = NaturalLanguageParser(llm=None)
        
        # 测试无法精确解析的断言
        assertion = parser._parse_assertion("这是一个无法精确解析的断言")
        assert isinstance(assertion, Assertion)
        assert assertion.type == AssertionType.TEXT_CONTAINS
        assert assertion.element == "页面"
    
    def test_calculate_confidence(self):
        """测试计算解析置信度"""
        parser = NaturalLanguageParser(llm=None)
        
        # 测试不同匹配类型的置信度
        exact_confidence = parser._calculate_confidence("exact", has_element=True, has_value=True)
        partial_confidence = parser._calculate_confidence("partial", has_element=True, has_value=True)
        fuzzy_confidence = parser._calculate_confidence("fuzzy", has_element=True, has_value=True)
        fallback_confidence = parser._calculate_confidence("fallback", has_element=True, has_value=True)
        
        # 验证置信度排序
        assert exact_confidence > partial_confidence
        assert partial_confidence > fuzzy_confidence
        assert fuzzy_confidence > fallback_confidence
        
        # 测试元素和值加成
        with_element = parser._calculate_confidence("exact", has_element=True, has_value=False)
        with_value = parser._calculate_confidence("exact", has_element=False, has_value=True)
        with_both = parser._calculate_confidence("exact", has_element=True, has_value=True)
        
        assert with_both > with_element
        assert with_both > with_value
        assert with_element > parser._calculate_confidence("exact", has_element=False, has_value=False)
        assert with_value > parser._calculate_confidence("exact", has_element=False, has_value=False)
    
    def test_calculate_assertion_confidence(self):
        """测试计算断言解析置信度"""
        parser = NaturalLanguageParser(llm=None)
        
        # 测试不同匹配类型的断言置信度
        exact_confidence = parser._calculate_assertion_confidence("exact", has_element=True, has_expected=True)
        partial_confidence = parser._calculate_assertion_confidence("partial", has_element=True, has_expected=True)
        fuzzy_confidence = parser._calculate_assertion_confidence("fuzzy", has_element=True, has_expected=True)
        fallback_confidence = parser._calculate_assertion_confidence("fallback", has_element=True, has_expected=True)
        
        # 验证置信度排序
        assert exact_confidence > partial_confidence
        assert partial_confidence > fuzzy_confidence
        assert fuzzy_confidence > fallback_confidence
        
        # 测试元素和预期值加成
        with_element = parser._calculate_assertion_confidence("exact", has_element=True, has_expected=False)
        with_expected = parser._calculate_assertion_confidence("exact", has_element=False, has_expected=True)
        with_both = parser._calculate_assertion_confidence("exact", has_element=True, has_expected=True)
        
        assert with_both > with_element
        assert with_both > with_expected
    
    def test_rule_engine_integration(self):
        """测试规则引擎集成"""
        parser = NaturalLanguageParser(llm=None)
        
        # 验证规则引擎集成
        assert parser.rule_engine is not None
        
        # 测试规则引擎匹配
        rule_result = parser.rule_engine.match("点击登录按钮")
        assert rule_result is not None
        assert rule_result.action_type == "click"
        assert rule_result.element_name is not None
        assert rule_result.confidence > 0.0
    
    def test_parse_step_text(self):
        """测试解析步骤文本"""
        parser = NaturalLanguageParser(llm=None)
        
        # 测试点击操作
        step = parser._parse_step_text("点击登录按钮", 1)
        assert isinstance(step, TestStep)
        assert step.action == "click"
        assert step.element_name is not None
        
        # 测试输入操作
        step = parser._parse_step_text("输入用户名：admin", 1)
        assert isinstance(step, TestStep)
        assert step.action == "input"
        assert step.element_name is not None
        assert step.value is not None
        
        # 测试选择操作
        step = parser._parse_step_text("选择下拉框", 1)
        assert isinstance(step, TestStep)
        assert step.action == "select"
        assert step.element_name is not None
        
        # 测试导航操作
        step = parser._parse_step_text("访问 https://example.com", 1)
        assert isinstance(step, TestStep)
        assert step.action == "navigate"
        assert step.url is not None
        
        # 测试断言操作
        step = parser._parse_step_text("断言页面包含登录成功", 1)
        assert isinstance(step, TestStep)
        assert step.action == "assert"
        assert step.expected is not None
        
        # 测试搜索操作
        step = parser._parse_step_text("搜索关键词", 1)
        assert isinstance(step, TestStep)
        assert step.action == "search"
        assert step.query is not None
        
        # 测试返回操作
        step = parser._parse_step_text("返回上一页", 1)
        assert isinstance(step, TestStep)
        assert step.action == "go_back"
    
    def test_parse_step_text_fallback(self):
        """测试解析无法识别的步骤文本"""
        parser = NaturalLanguageParser(llm=None)
        
        # 测试无法识别的步骤
        step = parser._parse_step_text("这是一个无法识别的步骤", 1)
        assert step is None
    
    @pytest.mark.asyncio
    async def test_parse_single_assertion(self):
        """测试解析单个断言"""
        parser = NaturalLanguageParser(llm=None)
        
        # 测试解析单个断言
        assertion = await parser.parse_single_assertion("页面包含登录成功")
        assert isinstance(assertion, Assertion)
        assert assertion.type == AssertionType.TEXT_CONTAINS
        assert assertion.element == "页面"
        assert assertion.expected == "登录成功"
        print(f"✅ 单个断言解析成功: {assertion.type} - {assertion.expected}")
    
    def test_format_variables(self):
        """测试格式化变量显示"""
        parser = NaturalLanguageParser(llm=None)
        
        # 测试格式化变量
        variables = {"username": "admin", "password": "123456"}
        formatted = parser._format_variables(variables)
        assert "username = admin" in formatted
        assert "password = 123456" in formatted
        print(f"✅ 变量格式化成功: {formatted}")
    
    def test_parse_step_text_with_different_formats(self):
        """测试解析不同格式的步骤文本"""
        parser = NaturalLanguageParser(llm=None)
        
        # 测试多种输入格式
        formats = [
            "输入用户名：admin",
            "在用户名输入admin",
            "用户名输入admin"
        ]
        
        for input_format in formats:
            step = parser._parse_step_text(input_format, 1)
            assert isinstance(step, TestStep)
            assert step.action == "input"
            assert step.element_name is not None
            assert step.value == "admin"
            print(f"✅ 输入格式解析成功: {input_format}")
    
    def test_confidence_calculation_logic(self):
        """测试置信度计算逻辑"""
        parser = NaturalLanguageParser(llm=None)
        
        # 测试精确匹配的置信度
        exact_confidence = parser._calculate_confidence("exact", has_element=True, has_value=True)
        assert 0.9 < exact_confidence <= 1.0
        
        # 测试部分匹配的置信度
        partial_confidence = parser._calculate_confidence("partial", has_element=True, has_value=True)
        assert 0.7 < partial_confidence < 0.9
        
        # 测试模糊匹配的置信度
        fuzzy_confidence = parser._calculate_confidence("fuzzy", has_element=True, has_value=True)
        assert 0.5 < fuzzy_confidence < 0.7
        
        # 测试兜底匹配的置信度
        fallback_confidence = parser._calculate_confidence("fallback", has_element=True, has_value=True)
        assert 0.3 < fallback_confidence < 0.5
