"""
自定义组件库基类

定义组件规则和匹配结果的基类
"""

from dataclasses import dataclass
from typing import Optional, Dict, Any, Callable, List
from enum import Enum


@dataclass
class ComponentMatchResult:
    """组件匹配结果"""
    component_type: str  # 组件类型（如"级联选择器"、"日期范围选择器"）
    confidence: float  # 置信度 (0.0 - 1.0)
    metadata: Dict[str, Any] = None  # 额外信息（如选项列表、配置等）
    source: str = "custom"  # 识别来源（"generic"、"llm"、"custom"）
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}


class ComponentRule:
    """组件识别规则"""
    def __init__(
        self,
        name: str,
        priority: int,
        matcher: Callable,
        extractor: Callable,
        framework: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ):
        self.name = name
        self.priority = priority
        self.framework = framework
        self.matcher = matcher
        self.extractor = extractor
        self.metadata = metadata or {}


class CustomComponentLibrary:
    """自定义组件库"""
    
    def __init__(self):
        self.rules: List[ComponentRule] = []
        self._load_builtin_rules()
    
    def register_rule(self, rule: ComponentRule):
        """注册自定义规则"""
        self.rules.append(rule)
        # 按优先级排序
        self.rules.sort(key=lambda x: x.priority)
    
    def match(self, element_data: Dict[str, Any]) -> Optional[ComponentMatchResult]:
        """
        尝试匹配自定义组件
        
        注意：这个方法在Python层调用，element_data是从JavaScript提取的元素信息
        实际的匹配逻辑需要在JavaScript中实现，这里主要用于规则管理
        
        Args:
            element_data: 从JavaScript提取的元素信息字典
            
        Returns:
            ComponentMatchResult或None
        """
        # 注意：实际的匹配逻辑在JavaScript的extractor.py中实现
        # 这里主要用于规则管理和Python层的降级处理
        return None
    
    def get_rules_for_js(self) -> List[Dict[str, Any]]:
        """
        获取规则列表（用于传递给JavaScript）
        
        Returns:
            规则列表（可序列化的格式）
        """
        # 注意：JavaScript无法直接执行Python函数
        # 需要将规则转换为可序列化的格式（如JSON）
        # 或者使用字符串形式的匹配逻辑
        return []
    
    def _load_builtin_rules(self):
        """加载内置规则（Element UI、Ant Design等）"""
        # 内置规则将在builtin/目录中实现
        pass

