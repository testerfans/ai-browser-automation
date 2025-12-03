"""
测试用例数据模型
定义自然语言用例、结构化用例、精准用例的数据结构
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, List, Dict, Any
from datetime import datetime


class ActionType(str, Enum):
    """操作类型（支持所有 browser-use actions）"""
    # 导航操作
    NAVIGATE = "navigate"
    SEARCH = "search"
    GO_BACK = "go_back"
    
    # 元素交互操作
    CLICK = "click"
    INPUT = "input"
    SELECT = "select"
    UPLOAD = "upload"
    SEND_KEYS = "send_keys"
    
    # 页面操作
    SCROLL = "scroll"
    SCROLL_TO_TEXT = "scroll_to_text"
    WAIT = "wait"
    SCREENSHOT = "screenshot"
    
    # 标签页操作
    SWITCH = "switch"
    CLOSE = "close"
    
    # 数据提取
    EXTRACT = "extract"
    FIND_TEXT = "find_text"
    
    # 下拉框操作
    DROPDOWN_OPTIONS = "dropdown_options"
    
    # 断言操作
    ASSERT = "assert"


class AssertionType(str, Enum):
    """断言类型"""
    # 基础断言
    ELEMENT_EXISTS = "element_exists"
    TEXT_CONTAINS = "text_contains"
    TEXT_EQUALS = "text_equals"
    TEXT_NOT_CONTAINS = "text_not_contains"
    NUMBER_COMPARE = "number_compare"
    ELEMENT_ATTRIBUTE = "element_attribute"
    
    # Playwright 断言
    TO_HAVE_TEXT = "to_have_text"
    TO_HAVE_VALUE = "to_have_value"
    TO_BE_CHECKED = "to_be_checked"
    TO_BE_DISABLED = "to_be_disabled"
    TO_BE_EDITABLE = "to_be_editable"
    TO_BE_VISIBLE = "to_be_visible"
    TO_BE_HIDDEN = "to_be_hidden"
    TO_HAVE_CLASS = "to_have_class"
    TO_HAVE_COUNT = "to_have_count"
    TO_HAVE_ID = "to_have_id"
    TO_HAVE_TITLE = "to_have_title"
    TO_HAVE_URL = "to_have_url"


@dataclass
class Assertion:
    """断言定义"""
    type: AssertionType  # 断言类型
    element: Optional[str] = None  # 元素描述（自然语言）
    expected: Optional[str] = None  # 期望值
    operator: Optional[str] = None  # 比较操作符（对于数字比较）
    attribute: Optional[str] = None  # 属性名（对于属性断言）
    description: Optional[str] = None  # 断言描述（用于日志）
    confidence: float = 0.0  # 断言可信度 (0-1)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "type": self.type.value,
            "element": self.element,
            "expected": self.expected,
            "operator": self.operator,
            "attribute": self.attribute,
            "description": self.description,
            "confidence": self.confidence,
        }


@dataclass
class TestStep:
    """测试步骤（结构化用例中的步骤）"""
    action: ActionType
    element_name: Optional[str] = None  # 控件名称（自然语言描述）
    value: Optional[str] = None  # 测试数据
    url: Optional[str] = None  # 导航 URL
    assert_type: Optional[str] = None  # 断言类型
    expected: Optional[str] = None  # 预期结果
    timeout: Optional[int] = None  # 超时时间
    failure_continue: bool = False  # 失败是否继续
    confidence: float = 0.0  # 步骤可信度 (0-1)
    # 扩展参数（支持更多 browser-use actions）
    query: Optional[str] = None  # 搜索查询或提取查询
    engine: Optional[str] = None  # 搜索引擎（duckduckgo, google, bing）
    new_tab: bool = False  # 是否在新标签页打开
    keys: Optional[str] = None  # 按键（send_keys）
    tab_id: Optional[str] = None  # 标签页 ID（switch, close）
    coordinate_x: Optional[int] = None  # 坐标 X（click）
    coordinate_y: Optional[int] = None  # 坐标 Y（click）
    down: bool = True  # 滚动方向（scroll）
    pages: Optional[float] = None  # 滚动页数（scroll）
    extract_links: bool = False  # 是否提取链接（extract）
    start_from_char: int = 0  # 起始字符位置（extract）


@dataclass
class PreciseStep:
    """精准步骤（精准用例中的步骤，包含精确元素定位）"""
    action: ActionType
    element_index: Optional[int] = None  # 精确的元素索引
    element_selector: Optional[str] = None  # 精确的选择器
    element_name: Optional[str] = None  # 原始元素名称（用于降级匹配）
    value: Optional[str] = None  # 测试数据
    url: Optional[str] = None  # 导航 URL
    assert_type: Optional[str] = None  # 断言类型
    expected: Optional[str] = None  # 预期结果
    confidence: float = 0.0  # 匹配可信度 (0-1)
    timeout: Optional[int] = None  # 超时时间
    failure_continue: bool = False  # 失败是否继续
    # 扩展参数（支持更多 browser-use actions）
    query: Optional[str] = None  # 搜索查询或提取查询
    engine: Optional[str] = None  # 搜索引擎（duckduckgo, google, bing）
    new_tab: bool = False  # 是否在新标签页打开
    keys: Optional[str] = None  # 按键（send_keys）
    tab_id: Optional[str] = None  # 标签页 ID（switch, close）
    coordinate_x: Optional[int] = None  # 坐标 X（click）
    coordinate_y: Optional[int] = None  # 坐标 Y（click）
    down: bool = True  # 滚动方向（scroll）
    pages: Optional[float] = None  # 滚动页数（scroll）
    extract_links: bool = False  # 是否提取链接（extract）
    start_from_char: int = 0  # 起始字符位置（extract）


@dataclass
class NaturalLanguageCase:
    """自然语言用例"""
    name: str  # 用例名称
    priority: str = "P1"  # 用例优先级
    description: str = ""  # 用例描述
    variables: Dict[str, str] = field(default_factory=dict)  # 变量定义
    steps: List[str] = field(default_factory=list)  # 用例步骤（自然语言）
    assertions: List[str] = field(default_factory=list)  # 断言（自然语言）
    failure_continue: bool = False  # 失败是否继续
    created_at: datetime = field(default_factory=datetime.now)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "NaturalLanguageCase":
        """从字典创建自然语言用例"""
        return cls(
            name=data.get("name", ""),
            priority=data.get("priority", "P1"),
            description=data.get("description", ""),
            variables=data.get("variables", {}),
            steps=data.get("steps", []),
            assertions=data.get("assertions", []),
            failure_continue=data.get("failure_continue", False),
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "priority": self.priority,
            "description": self.description,
            "variables": self.variables,
            "steps": self.steps,
            "assertions": self.assertions,
            "failure_continue": self.failure_continue,
            "created_at": self.created_at.isoformat(),
        }


@dataclass
class StructuredTestCase:
    """结构化用例（阶段一输出）"""
    name: str  # 用例名称
    priority: str = "P1"  # 用例优先级
    description: str = ""  # 用例描述
    variables: Dict[str, Any] = field(default_factory=dict)  # 已解析的变量值
    steps: List[TestStep] = field(default_factory=list)  # 测试步骤
    assertions: List[Assertion] = field(default_factory=list)  # 断言（改为 Assertion 对象列表）
    failure_continue: bool = False  # 失败是否继续
    source_case: Optional[NaturalLanguageCase] = None  # 原始自然语言用例
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "priority": self.priority,
            "description": self.description,
            "variables": self.variables,
            "steps": [
                {
                    "action": step.action.value,
                    "element_name": step.element_name,
                    "value": step.value,
                    "url": step.url,
                    "assert_type": step.assert_type,
                    "expected": step.expected,
                    "timeout": step.timeout,
                    "failure_continue": step.failure_continue,
                    "confidence": step.confidence,
                    "query": step.query,
                    "engine": step.engine,
                    "new_tab": step.new_tab,
                    "keys": step.keys,
                    "tab_id": step.tab_id,
                    "coordinate_x": step.coordinate_x,
                    "coordinate_y": step.coordinate_y,
                    "down": step.down,
                    "pages": step.pages,
                    "extract_links": step.extract_links,
                    "start_from_char": step.start_from_char,
                }
                for step in self.steps
            ],
            "assertions": [
                assertion.to_dict() if hasattr(assertion, 'to_dict') else assertion
                for assertion in self.assertions
            ],  # 序列化 Assertion 对象（兼容 dict 和 Assertion 混合）
            "failure_continue": self.failure_continue,
        }


@dataclass
class PreciseTestCase:
    """精准用例（阶段二输出，可执行）"""
    name: str  # 用例名称
    priority: str = "P1"  # 用例优先级
    description: str = ""  # 用例描述
    steps: List[PreciseStep] = field(default_factory=list)  # 精准步骤
    assertions: List[Assertion] = field(default_factory=list)  # 断言（改为 Assertion 对象列表）
    failure_continue: bool = False  # 失败是否继续
    avg_confidence: float = 0.0  # 平均可信度
    source_structured_case: Optional[StructuredTestCase] = None  # 原始结构化用例
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "name": self.name,
            "priority": self.priority,
            "description": self.description,
            "steps": [
                {
                    "action": step.action.value,
                    "element_index": step.element_index,
                    "element_selector": step.element_selector,
                    "element_name": step.element_name,
                    "value": step.value,
                    "url": step.url,
                    "assert_type": step.assert_type,
                    "expected": step.expected,
                    "confidence": step.confidence,
                    "timeout": step.timeout,
                    "failure_continue": step.failure_continue,
                    "query": step.query,
                    "engine": step.engine,
                    "new_tab": step.new_tab,
                    "keys": step.keys,
                    "tab_id": step.tab_id,
                    "coordinate_x": step.coordinate_x,
                    "coordinate_y": step.coordinate_y,
                    "down": step.down,
                    "pages": step.pages,
                    "extract_links": step.extract_links,
                    "start_from_char": step.start_from_char,
                }
                for step in self.steps
            ],
            "assertions": [
                assertion.to_dict() if hasattr(assertion, 'to_dict') else assertion
                for assertion in self.assertions
            ],  # 序列化 Assertion 对象（兼容 dict 和 Assertion 混合）
            "failure_continue": self.failure_continue,
            "avg_confidence": self.avg_confidence,
        }
    
    def calculate_avg_confidence(self) -> float:
        """计算平均可信度"""
        if not self.steps:
            return 0.0
        confidences = [step.confidence for step in self.steps if step.confidence > 0]
        if not confidences:
            return 0.0
        self.avg_confidence = sum(confidences) / len(confidences)
        return self.avg_confidence

