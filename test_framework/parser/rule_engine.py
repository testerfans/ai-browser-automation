"""
正则规则引擎
支持多种匹配模式：精确匹配、关键词匹配、正则匹配、模板匹配
"""

import re
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class MatchType(str, Enum):
    """匹配类型"""
    EXACT = "exact"  # 精确匹配
    KEYWORD = "keyword"  # 关键词匹配
    REGEX = "regex"  # 正则匹配
    TEMPLATE = "template"  # 模板匹配


@dataclass
class RuleMatchResult:
    """规则匹配结果"""
    match_type: MatchType  # 匹配类型
    action_type: str  # 操作类型
    element_name: Optional[str] = None  # 元素名称
    value: Optional[str] = None  # 操作值
    confidence: float = 0.0  # 匹配置信度
    metadata: Dict[str, Any] = None  # 额外元数据

    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


@dataclass
class Rule:
    """规则定义"""
    id: str  # 规则ID
    name: str  # 规则名称
    match_type: MatchType  # 匹配类型
    pattern: str  # 匹配模式
    action_type: str  # 操作类型
    element_template: Optional[str] = None  # 元素名称模板
    value_template: Optional[str] = None  # 操作值模板
    priority: int = 100  # 规则优先级，值越小优先级越高
    enabled: bool = True  # 规则是否启用
    
    # 预编译正则表达式，提高匹配速度
    _compiled_regex: Optional[re.Pattern] = None
    
    def __post_init__(self):
        # 预编译正则表达式
        if self.match_type == MatchType.REGEX:
            self._compiled_regex = re.compile(self.pattern)
        elif self.match_type == MatchType.TEMPLATE:
            # 预编译模板生成的正则表达式
            regex_pattern = re.sub(r"\{(\w+)\}", r"(?P<\1>.*?)", self.pattern)
            self._compiled_regex = re.compile(regex_pattern)

    def match(self, text: str) -> Optional[RuleMatchResult]:
        """应用规则匹配文本"""
        if not self.enabled:
            return None

        match_result = None
        
        if self.match_type == MatchType.EXACT:
            match_result = self._match_exact(text)
        elif self.match_type == MatchType.KEYWORD:
            match_result = self._match_keyword(text)
        elif self.match_type == MatchType.REGEX:
            match_result = self._match_regex(text)
        elif self.match_type == MatchType.TEMPLATE:
            match_result = self._match_template(text)
        
        if match_result:
            # 设置规则元数据
            match_result.metadata["rule_id"] = self.id
            match_result.metadata["rule_name"] = self.name
            
        return match_result

    def _calculate_confidence(self, match_type: MatchType, extracted_data: dict, match_context: dict) -> float:
        """
        优化的置信度计算算法
        
        考虑多种因素：
        1. 匹配类型（精确匹配 > 正则匹配 > 模板匹配 > 关键词匹配）
        2. 提取数据的完整性（元素名称、值、URL等）
        3. 匹配的精确性（完全匹配 vs 部分匹配）
        4. 匹配上下文（如关键词匹配中的匹配比例）
        
        Args:
            match_type: 匹配类型
            extracted_data: 提取的数据字典，包含element_name, value, url等
            match_context: 匹配上下文，包含额外的匹配信息
            
        Returns:
            float: 置信度分数 (0.0-1.0)
        """
        # 1. 基础置信度（基于匹配类型）
        base_confidence = {
            MatchType.EXACT: 0.95,
            MatchType.REGEX: 0.90,
            MatchType.TEMPLATE: 0.85,
            MatchType.KEYWORD: 0.80
        }[match_type]
        
        # 2. 提取数据完整性加成
        data_bonus = 0.0
        
        # 元素名称加成（0.05-0.10）
        if extracted_data.get('element_name'):
            data_bonus += 0.05
        
        # 值加成（0.05-0.10）
        if extracted_data.get('value'):
            data_bonus += 0.05
        
        # URL加成（0.05，仅适用于navigate操作）
        if extracted_data.get('url'):
            data_bonus += 0.05
        
        # 3. 匹配精确性加成
        precision_bonus = 0.0
        
        if match_type == MatchType.KEYWORD:
            # 关键词匹配比例加成
            match_ratio = match_context.get('match_ratio', 1.0)
            precision_bonus = match_ratio * 0.1
        elif match_type == MatchType.REGEX:
            # 正则匹配组数量加成
            group_count = match_context.get('group_count', 0)
            precision_bonus = min(group_count * 0.02, 0.10)
        elif match_type == MatchType.TEMPLATE:
            # 模板占位符填充比例加成
            placeholder_ratio = match_context.get('placeholder_ratio', 1.0)
            precision_bonus = placeholder_ratio * 0.08
        
        # 4. 匹配长度加成（较长的匹配通常更可靠）
        match_length = match_context.get('match_length', 0)
        length_bonus = min(match_length / 100 * 0.05, 0.05)
        
        # 5. 计算总置信度
        total_confidence = base_confidence + data_bonus + precision_bonus + length_bonus
        
        # 确保置信度在0.0-1.0范围内
        return min(max(total_confidence, 0.0), 1.0)
    
    def _match_exact(self, text: str) -> Optional[RuleMatchResult]:
        """精确匹配"""
        if text == self.pattern:
            extracted_data = {
                'element_name': self.element_template,
                'value': self.value_template
            }
            match_context = {
                'match_length': len(text)
            }
            
            confidence = self._calculate_confidence(
                MatchType.EXACT, extracted_data, match_context
            )
            
            return RuleMatchResult(
                match_type=MatchType.EXACT,
                action_type=self.action_type,
                element_name=self.element_template,
                value=self.value_template,
                confidence=confidence
            )
        return None

    def _match_keyword(self, text: str) -> Optional[RuleMatchResult]:
        """关键词匹配"""
        # 优化：使用集合进行快速匹配
        text_lower = text.lower()
        pattern_lower = self.pattern.lower()
        
        # 简单关键词匹配优化
        keywords = pattern_lower.split()
        if not any(word in text_lower for word in keywords):
            return None
            
        # 计算匹配比例
        matched_keywords = sum(1 for keyword in keywords if keyword in text_lower)
        match_ratio = matched_keywords / len(keywords)
        
        if matched_keywords > 0:
            extracted_data = {
                'element_name': self.element_template,
                'value': self.value_template
            }
            match_context = {
                'match_ratio': match_ratio,
                'match_length': len(text)
            }
            
            confidence = self._calculate_confidence(
                MatchType.KEYWORD, extracted_data, match_context
            )
            
            return RuleMatchResult(
                match_type=MatchType.KEYWORD,
                action_type=self.action_type,
                element_name=self.element_template,
                value=self.value_template,
                confidence=confidence
            )
        
        return None

    def _match_regex(self, text: str) -> Optional[RuleMatchResult]:
        """正则匹配"""
        # 使用预编译的正则表达式
        if not self._compiled_regex:
            return None
            
        match = self._compiled_regex.match(text)
        if match:
            element_name = None
            value = None
            
            # 获取捕获组
            groups = match.groups()
            group_dict = match.groupdict()
            
            # 提取元素名称
            if self.element_template:
                # 同时尝试索引占位符和命名占位符
                element_name = self._render_template(self.element_template, groups)
                # 如果是模板格式，尝试命名占位符
                if element_name == self.element_template and group_dict:
                    element_name = self._render_template(self.element_template, group_dict)
            
            # 提取操作值
            if self.value_template:
                # 同时尝试索引占位符和命名占位符
                value = self._render_template(self.value_template, groups)
                # 如果是模板格式，尝试命名占位符
                if value == self.value_template and group_dict:
                    value = self._render_template(self.value_template, group_dict)
            
            # 提取URL（如果有）
            url = None
            if self.action_type == "navigate" and groups:
                for group in groups:
                    if group and (group.startswith("http://") or group.startswith("https://")):
                        url = group
                        break
            
            extracted_data = {
                'element_name': element_name,
                'value': value,
                'url': url
            }
            
            match_context = {
                'group_count': len(groups),
                'match_length': len(text)
            }
            
            confidence = self._calculate_confidence(
                MatchType.REGEX, extracted_data, match_context
            )
            
            return RuleMatchResult(
                match_type=MatchType.REGEX,
                action_type=self.action_type,
                element_name=element_name,
                value=value,
                confidence=confidence
            )
        
        return None

    def _match_template(self, text: str) -> Optional[RuleMatchResult]:
        """模板匹配
        模板格式示例："在{element}输入{value}"
        """
        # 使用预编译的正则表达式
        if not self._compiled_regex:
            return None
            
        match = self._compiled_regex.match(text)
        if match:
            element_name = None
            value = None
            
            # 获取捕获组
            group_dict = match.groupdict()
            
            # 提取元素名称
            if self.element_template:
                element_name = self._render_template(self.element_template, group_dict)
            elif "element" in group_dict:
                element_name = group_dict["element"].strip()
            
            # 提取操作值
            if self.value_template:
                value = self._render_template(self.value_template, group_dict)
            elif "value" in group_dict:
                value = group_dict["value"].strip()
            
            # 计算模板占位符填充比例
            total_placeholders = 0
            filled_placeholders = 0
            
            # 检查模板中的占位符
            if self.element_template or "element" in group_dict:
                total_placeholders += 1
                if element_name:
                    filled_placeholders += 1
            
            if self.value_template or "value" in group_dict:
                total_placeholders += 1
                if value:
                    filled_placeholders += 1
            
            placeholder_ratio = filled_placeholders / total_placeholders if total_placeholders > 0 else 1.0
            
            extracted_data = {
                'element_name': element_name,
                'value': value
            }
            
            match_context = {
                'placeholder_ratio': placeholder_ratio,
                'group_count': len(group_dict),
                'match_length': len(text)
            }
            
            confidence = self._calculate_confidence(
                MatchType.TEMPLATE, extracted_data, match_context
            )
            
            return RuleMatchResult(
                match_type=MatchType.TEMPLATE,
                action_type=self.action_type,
                element_name=element_name,
                value=value,
                confidence=confidence
            )
        
        return None

    def _render_template(self, template: str, groups: Dict[str, str] | tuple) -> str:
        """渲染模板，替换占位符
        
        支持两种占位符格式：
        1. {0}, {1} 等索引占位符（用于正则捕获组）
        2. {{element}}, {{value}} 等命名占位符
        """
        if not template:
            return ""
            
        result = template
        
        # 处理索引占位符 {0}, {1} 等（用于正则捕获组）
        if isinstance(groups, tuple):
            for i, value in enumerate(groups):
                result = result.replace(f"{{{i}}}", value)
        elif isinstance(groups, dict):
            # 处理命名占位符 {{element}}, {{value}} 等
            for key, value in groups.items():
                # 替换 {{key}} 格式
                result = result.replace(f"{{{{{key}}}}}", value)
                # 替换 {key} 格式
                result = result.replace(f"{{{key}}}", value)
        
        return result


class RuleEngine:
    """规则引擎"""
    
    def __init__(self, cache_size: int = 200):
        self.rules: List[Rule] = []
        self._load_default_rules()
        # 使用更高效的缓存结构，提高匹配速度
        from collections import OrderedDict
        self._match_cache = OrderedDict()  # key: text, value: RuleMatchResult
        self._cache_size = cache_size
        self._hit_count = 0  # 缓存命中次数
        self._total_count = 0  # 总匹配次数
    
    def add_rule(self, rule: Rule):
        """添加规则"""
        self.rules.append(rule)
        # 按优先级排序，优先级值越小优先级越高
        self.rules.sort(key=lambda r: (r.priority, r.id))
    
    def remove_rule(self, rule_id: str):
        """移除规则"""
        self.rules = [rule for rule in self.rules if rule.id != rule_id]
    
    def update_rule(self, rule: Rule):
        """更新规则"""
        for i, r in enumerate(self.rules):
            if r.id == rule.id:
                self.rules[i] = rule
                # 重新排序
                self.rules.sort(key=lambda r: (r.priority, r.id))
                break
    
    def match(self, text: str) -> Optional[RuleMatchResult]:
        """
        应用所有规则匹配文本，返回最佳匹配结果
        
        Returns:
            RuleMatchResult: 最佳匹配结果，如果没有匹配则返回None
        """
        self._total_count += 1
        
        # 检查缓存（使用更高效的字典查找）
        if text in self._match_cache:
            self._hit_count += 1
            # 更新缓存位置（移到最前面，表示最近使用）
            result = self._match_cache.pop(text)
            self._match_cache[text] = result
            return result
        
        best_result: Optional[RuleMatchResult] = None
        best_confidence = 0.0
        
        # 优化匹配顺序：优先匹配精确匹配和正则匹配规则
        for rule in self.rules:
            # 跳过已禁用的规则
            if not rule.enabled:
                continue
                
            result = rule.match(text)
            if result:
                logger.debug(f"规则匹配成功: {rule.id} - {rule.name}，置信度: {result.confidence}")
                if result.confidence > best_confidence:
                    best_confidence = result.confidence
                    best_result = result
                    # 如果置信度已经很高，提前结束匹配
                    if best_confidence >= 0.95:
                        break
        
        # 保存到缓存
        if best_result:
            # 直接插入缓存，避免重复调用_add_to_cache
            if text in self._match_cache:
                del self._match_cache[text]
            self._match_cache[text] = best_result
            # 控制缓存大小
            if len(self._match_cache) > self._cache_size:
                # 移除最旧的缓存项（OrderedDict的第一个元素）
                self._match_cache.popitem(last=False)
        
        # 定期输出缓存命中率
        if self._total_count % 100 == 0:
            hit_rate = (self._hit_count / self._total_count) * 100
            logger.debug(f"规则引擎缓存命中率: {hit_rate:.2f}% (命中: {self._hit_count}, 总请求: {self._total_count})")
        
        return best_result
        
    def _add_to_cache(self, text: str, result: RuleMatchResult):
        """
        添加到缓存，实现LRU（最近最少使用）淘汰机制
        
        使用OrderedDict实现LRU，确保最近使用的缓存项在字典末尾
        """
        # 如果已存在，先删除旧的位置
        if text in self._match_cache:
            del self._match_cache[text]
        # 添加到字典末尾（最新使用）
        self._match_cache[text] = result
        # 如果超过缓存大小，移除最旧的项（字典开头）
        if len(self._match_cache) > self._cache_size:
            self._match_cache.pop(next(iter(self._match_cache)))
    
    def match_all(self, text: str) -> List[RuleMatchResult]:
        """应用所有规则匹配文本，返回所有匹配结果"""
        results = []
        
        for rule in self.rules:
            result = rule.match(text)
            if result:
                results.append(result)
        
        # 按置信度降序排序
        results.sort(key=lambda r: r.confidence, reverse=True)
        return results
    
    def _load_default_rules(self):
        """加载默认规则"""
        # 导航操作规则
        self.add_rule(Rule(
            id="navigate-001",
            name="访问URL",
            match_type=MatchType.REGEX,
            pattern=r"访问\s+([https?://][^\s]+)",
            action_type="navigate",
            value_template="{0}",
            priority=10
        ))
        
        self.add_rule(Rule(
            id="navigate-002",
            name="打开URL",
            match_type=MatchType.REGEX,
            pattern=r"打开\s+([https?://][^\s]+)",
            action_type="navigate",
            value_template="{0}",
            priority=10
        ))
        
        # 输入操作规则
        self.add_rule(Rule(
            id="input-001",
            name="XX输入YY格式",
            match_type=MatchType.REGEX,
            pattern=r"^([^\s输入]+)输入([^\s，。]+)$",
            action_type="input",
            element_template="{0}",
            value_template="{1}",
            priority=5
        ))
        
        self.add_rule(Rule(
            id="input-002",
            name="在XX输入YY格式",
            match_type=MatchType.TEMPLATE,
            pattern="在{element}输入{value}",
            action_type="input",
            priority=5
        ))
        
        self.add_rule(Rule(
            id="input-003",
            name="输入XX：YY格式",
            match_type=MatchType.REGEX,
            pattern=r"输入([^：:]+)[：:]\s*(.+)",
            action_type="input",
            element_template="{0}",
            value_template="{1}",
            priority=10
        ))
        
        # 点击操作规则
        self.add_rule(Rule(
            id="click-001",
            name="点击XX格式",
            match_type=MatchType.REGEX,
            pattern=r"点击([^按钮链接]+)(?:按钮|链接)?",
            action_type="click",
            element_template="{0}",
            priority=5
        ))
        
        # 选择操作规则
        self.add_rule(Rule(
            id="select-001",
            name="选择XX格式",
            match_type=MatchType.REGEX,
            pattern=r"选择([^下拉]+)(?:下拉)?",
            action_type="select",
            element_template="{0}",
            priority=10
        ))
        
        self.add_rule(Rule(
            id="select-002",
            name="选择YY选项格式",
            match_type=MatchType.REGEX,
            pattern=r"选择\s+([^\s]+)",
            action_type="select",
            value_template="{0}",
            priority=15
        ))
        
        # 搜索操作规则
        self.add_rule(Rule(
            id="search-001",
            name="搜索XX格式",
            match_type=MatchType.REGEX,
            pattern=r'search\s+["\']?([^"\']+)["\']?',
            action_type="search",
            value_template="{0}",
            priority=10
        ))
        
        # 返回操作规则
        self.add_rule(Rule(
            id="go-back-001",
            name="返回操作",
            match_type=MatchType.KEYWORD,
            pattern="返回 后退 go back",
            action_type="go_back",
            priority=5
        ))
        
        # 断言操作规则
        self.add_rule(Rule(
            id="assert-001",
            name="断言页面包含XX",
            match_type=MatchType.REGEX,
            pattern=r'(?:断言|验证|检查)页面(?:存在|包含|含有)["\']?([^"\']+)["\']?',
            action_type="assert",
            element_template="页面",
            value_template="{0}",
            priority=10
        ))
        
        self.add_rule(Rule(
            id="assert-002",
            name="断言URL包含XX",
            match_type=MatchType.REGEX,
            pattern=r'(?:断言|验证|检查)URL(?:包含|含有)["\']?([^"\']+)["\']?',
            action_type="assert",
            element_template="URL",
            value_template="{0}",
            priority=10
        ))
        
        # 截图操作规则
        self.add_rule(Rule(
            id="screenshot-001",
            name="截图操作",
            match_type=MatchType.KEYWORD,
            pattern="截图 screenshot",
            action_type="screenshot",
            priority=15
        ))
        
        logger.info(f"加载了 {len(self.rules)} 条默认规则")
