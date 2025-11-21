"""
浏览器状态视图模型
用于表示浏览器的当前状态
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from test_framework.dom.models import DOMState


@dataclass
class TabInfo:
    """标签页信息"""
    url: str
    title: str
    target_id: Optional[str] = None


@dataclass
class BrowserState:
    """浏览器状态"""
    url: str
    title: str
    dom_state: DOMState
    screenshot: Optional[str] = None
    tabs: List[TabInfo] = field(default_factory=list)
    
    # 兼容 browser-use 的 BrowserStateSummary
    # 为了向后兼容，保留这些字段
    pixels_above: int = 0
    pixels_below: int = 0
    browser_errors: List[str] = field(default_factory=list)
    is_pdf_viewer: bool = False
    recent_events: Optional[str] = None
    pending_network_requests: List[Dict[str, any]] = field(default_factory=list)
    closed_popup_messages: List[str] = field(default_factory=list)


# 类型别名，用于向后兼容
BrowserStateSummary = BrowserState

