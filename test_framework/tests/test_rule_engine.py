"""
规则引擎单元测试
测试规则匹配、缓存机制和置信度计算等核心功能
"""

import pytest
from test_framework.parser.rule_engine import RuleEngine, Rule, MatchType


class TestRuleEngine:
    """规则引擎测试类"""
    
    def test_rule_engine_initialization(self):
        """测试规则引擎初始化"""
        rule_engine = RuleEngine(cache_size=100)
        assert rule_engine is not None
        # 检查是否加载了默认规则
        assert len(rule_engine.rules) > 0
    
    def test_exact_match(self):
        """测试精确匹配规则"""
        rule_engine = RuleEngine()
        # 测试精确匹配
        result = rule_engine.match("返回")
        assert result is not None
        assert result.action_type == "go_back"
        assert result.confidence > 0.0
    
    def test_regex_match(self):
        """测试正则匹配规则"""
        rule_engine = RuleEngine()
        # 测试正则匹配
        result = rule_engine.match("访问 https://example.com")
        assert result is not None
        assert result.action_type == "navigate"
        assert result.value == "https://example.com"
        assert result.confidence > 0.8
    
    def test_template_match(self):
        """测试模板匹配规则"""
        rule_engine = RuleEngine()
        # 测试模板匹配
        result = rule_engine.match("在用户名输入admin")
        assert result is not None
        assert result.action_type == "input"
        assert result.element_name is not None
        assert result.value is not None
        assert result.confidence > 0.7
    
    def test_keyword_match(self):
        """测试关键词匹配规则"""
        rule_engine = RuleEngine()
        # 测试关键词匹配
        result = rule_engine.match("截图")
        assert result is not None
        assert result.action_type == "screenshot"
        assert result.confidence > 0.6
    
    def test_cache_mechanism(self):
        """测试缓存机制"""
        rule_engine = RuleEngine(cache_size=5)
        
        # 第一次匹配，应该没有缓存
        result1 = rule_engine.match("点击登录按钮")
        assert result1 is not None
        assert rule_engine._hit_count == 0  # 缓存未命中
        assert rule_engine._total_count == 1
        
        # 第二次匹配相同文本，应该命中缓存
        result2 = rule_engine.match("点击登录按钮")
        assert result2 is not None
        assert rule_engine._hit_count == 1  # 缓存命中
        assert rule_engine._total_count == 2
        
        # 验证缓存结果一致
        assert result1.action_type == result2.action_type
        assert result1.element_name == result2.element_name
    
    def test_cache_size_limit(self):
        """测试缓存大小限制"""
        rule_engine = RuleEngine(cache_size=2)
        
        # 匹配多个不同的文本
        rule_engine.match("文本1")
        rule_engine.match("文本2")
        rule_engine.match("文本3")
        
        # 检查缓存大小
        assert len(rule_engine._match_cache) == 2
        # 文本1应该被淘汰，文本2和3应该在缓存中
        assert "文本1" not in rule_engine._match_cache
        assert "文本2" in rule_engine._match_cache
        assert "文本3" in rule_engine._match_cache
    
    def test_confidence_calculation(self):
        """测试置信度计算"""
        rule_engine = RuleEngine()
        
        # 测试不同类型匹配的置信度
        exact_result = rule_engine.match("返回")
        regex_result = rule_engine.match("访问 https://example.com")
        template_result = rule_engine.match("在用户名输入admin")
        keyword_result = rule_engine.match("截图")
        
        # 验证置信度排序：精确匹配 > 正则匹配 > 模板匹配 > 关键词匹配
        assert exact_result.confidence > regex_result.confidence
        assert regex_result.confidence > template_result.confidence
        assert template_result.confidence > keyword_result.confidence
    
    def test_rule_priority(self):
        """测试规则优先级"""
        rule_engine = RuleEngine()
        # 清除现有规则
        rule_engine.rules = []
        
        # 添加低优先级规则
        low_priority_rule = Rule(
            id="test-low",
            name="低优先级规则",
            match_type=MatchType.KEYWORD,
            pattern="测试关键词",
            action_type="test",
            priority=100
        )
        rule_engine.add_rule(low_priority_rule)
        
        # 添加高优先级规则
        high_priority_rule = Rule(
            id="test-high",
            name="高优先级规则",
            match_type=MatchType.EXACT,
            pattern="测试关键词",
            action_type="test-high",
            priority=10
        )
        rule_engine.add_rule(high_priority_rule)
        
        # 测试匹配结果
        result = rule_engine.match("测试关键词")
        assert result is not None
        # 应该匹配高优先级规则
        assert result.metadata["rule_id"] == "test-high"
        assert result.action_type == "test-high"
    
    def test_disabled_rule(self):
        """测试禁用规则"""
        rule_engine = RuleEngine()
        # 清除现有规则
        rule_engine.rules = []
        
        # 添加禁用规则
        disabled_rule = Rule(
            id="test-disabled",
            name="禁用规则",
            match_type=MatchType.EXACT,
            pattern="测试禁用规则",
            action_type="test",
            enabled=False
        )
        rule_engine.add_rule(disabled_rule)
        
        # 测试匹配结果
        result = rule_engine.match("测试禁用规则")
        assert result is None  # 禁用规则不应匹配
    
    def test_multiple_matches(self):
        """测试多个匹配结果"""
        rule_engine = RuleEngine()
        # 清除现有规则
        rule_engine.rules = []
        
        # 添加两个匹配同一文本的规则
        rule1 = Rule(
            id="rule1",
            name="规则1",
            match_type=MatchType.KEYWORD,
            pattern="测试关键词",
            action_type="action1",
            priority=10
        )
        rule_engine.add_rule(rule1)
        
        rule2 = Rule(
            id="rule2",
            name="规则2",
            match_type=MatchType.REGEX,
            pattern="测试.*",
            action_type="action2",
            priority=20
        )
        rule_engine.add_rule(rule2)
        
        # 测试匹配结果
        result = rule_engine.match("测试关键词")
        assert result is not None
        # 应该匹配优先级更高的规则（规则1）
        assert result.metadata["rule_id"] == "rule1"
        assert result.action_type == "action1"
    
    def test_no_match(self):
        """测试没有匹配结果的情况"""
        rule_engine = RuleEngine()
        # 测试没有匹配的文本
        result = rule_engine.match("这是一个没有匹配规则的文本")
        assert result is None
    
    def test_complex_rule_matching(self):
        """测试复杂规则匹配"""
        rule_engine = RuleEngine()
        
        # 测试输入规则
        result = rule_engine.match("输入用户名：admin")
        assert result is not None
        assert result.action_type == "input"
        assert result.element_name is not None
        assert result.value is not None
        
        # 测试选择规则
        result = rule_engine.match("选择下拉框")
        assert result is not None
        assert result.action_type == "select"
        
        # 测试断言规则
        result = rule_engine.match("断言页面包含错误信息")
        assert result is not None
        assert result.action_type == "assert"
