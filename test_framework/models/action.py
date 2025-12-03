"""
Action模型（v3.0核心协议）

定义识别引擎和执行引擎之间的标准交互协议
已全面覆盖 Playwright 99% 高频操作 + 测试场景专属操作
"""

from enum import Enum
from typing import List, Optional, Any, Dict
from pydantic import BaseModel, Field


class ActionType(str, Enum):
    """操作类型 - 完整覆盖 Playwright 高频操作 + 测试专属场景"""
    
    # ==================== 导航操作 ====================
    NAVIGATE = "navigate"          # 访问URL
    GO_BACK = "go_back"            # 浏览器返回
    GO_FORWARD = "go_forward"      # 浏览器前进
    REFRESH = "refresh"            # 刷新页面
    
    # ==================== 元素交互操作 ====================
    CLICK = "click"                        # 左键点击
    DOUBLE_CLICK = "double_click"          # 双击
    RIGHT_CLICK = "right_click"            # 右键点击 / 上下文点击
    INPUT = "input"                        # 输入文本（fill + type）
    CLEAR = "clear"                        # 清空输入框
    SELECT = "select"                      # 下拉框选择（select_option）
    CHECK = "check"                        # 勾选 checkbox / radio
    UNCHECK = "uncheck"                       # 取消勾选
    HOVER = "hover"                        # 鼠标悬停
    SCROLL_INTO_VIEW = "scroll_into_view"  # 滚动到元素可见
    SCROLL_PAGE = "scroll_page"            # 页面整体滚动（up/down/left/right）
    PRESS = "press"                        # 按键（如 "Enter", "Escape", "ArrowDown"）
    UPLOAD = "upload"                      # 文件上传
    DRAG_AND_DROP = "drag_and_drop"        # 拖拽到目标元素
    FOCUS = "focus"                        # 聚焦元素
    
    # ==================== 框架/窗口操作 ====================
    SWITCH_FRAME = "switch_frame"          # 切换到 iframe（支持名称/index/xpath）
    SWITCH_WINDOW = "switch_window"        # 切换窗口/标签页
    CLOSE_WINDOW = "close_window"          # 关闭当前窗口
    
    # ==================== 页面/浏览器操作 ====================
    WAIT = "wait"                          # 等待（时间或条件）
    WAIT_FOR_ELEMENT = "wait_for_element"  # 等待元素出现/可见/隐藏
    SCREENSHOT = "screenshot"              # 截图（全页或元素）
    EVALUATE = "evaluate"                  # 执行 JavaScript
    
    # ==================== 断言操作（统一入口，后续用 assertion_type 细分） ====================
    ASSERT = "assert"                      # 通用断言（文本、可见、URL、属性、计数等）
    
    # ==================== 特殊/扩展操作 ====================
    DOWNLOAD = "download"                  # 处理文件下载（等待下载事件）
    KEYBOARD_SHORTCUT = "keyboard_shortcut"  # 组合键（如 Ctrl+A）
    
    # ==================== 其他 ====================
    NONE = "none"                          # 无操作（占位或跳过）


class Locator(BaseModel):
    """定位器对象（支持多策略并行，执行引擎按置信度降序尝试）"""
    type: str  # "css", "xpath", "test_id", "text", "placeholder", "label", "role", "nth", "index"
    value: str  # 具体定位器值
    confidence: float  # 置信度 (0.0 - 1.0)
    metadata: Dict[str, Any] = Field(default_factory=dict)  # 额外信息，如 nth 索引、text 匹配类型等


class Action(BaseModel):
    """
    Action对象 - v3.0 核心协议
    
    识别引擎唯一输出格式
    执行引擎 / 断言引擎唯一输入格式
    完全解耦识别与执行
    """
    action_type: ActionType
    locators: List[Locator] = Field(
        default_factory=list,
        description="Top 1~5 高置信度定位器，按置信度降序排列，执行引擎自动依次尝试直到成功"
    )
    value: Optional[Any] = None                    # 操作值（如输入文本、选择值、按键名、JS代码）
    confidence: float = Field(0.0, ge=0.0, le=1.0)  # 整体置信度（取 locators 最高值或加权平均）
    description: str                               # 原始自然语言描述（用于日志/报告/调试）
    metadata: Dict[str, Any] = Field(default_factory=dict)  # 扩展字段
    
    # ==================== 专属扩展字段 ====================
    element_description: Optional[str] = None      # 自然语言元素描述（如"用户名输入框"）
    
    # 断言专属字段（当 action_type == ASSERT 时必填）
    assertion_type: Optional[str] = None           # "text_contains", "visible", "url_contains", "element_count", "attribute_equals" 等
    expected_value: Optional[Any] = None           # 断言预期值
    actual_value: Optional[Any] = None             # 执行后回填实际值（断言引擎填写）
    
    # 等待专属
    wait_type: Optional[str] = None                # "timeout", "element_visible", "url_contains", "network_idle"
    timeout: Optional[int] = None                  # 毫秒
    
    # 拖拽专属
    target_locators: List[Locator] = Field(default_factory=list)  # 拖拽目标定位器
    
    # 截图专属
    screenshot_type: Optional[str] = None          # "full_page", "element", "viewport"
    
    class Config:
        use_enum_values = True
        extra = "forbid"  # 严格模式，防止意外字段污染