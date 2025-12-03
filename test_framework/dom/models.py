"""
DOM 模型
用于表示和处理 DOM 元素
"""

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from enum import IntEnum


class NodeType(IntEnum):
    """节点类型（兼容 browser-use）"""
    ELEMENT_NODE = 1
    TEXT_NODE = 3
    DOCUMENT_NODE = 9
    DOCUMENT_FRAGMENT_NODE = 11


@dataclass
class DOMNode:
    """
    DOM 节点（增强语义化信息）
    
    包含丰富的语义化属性，用于提高自然语言匹配的准确性
    """
    # 基础信息
    node_id: int
    backend_node_id: int
    node_type: NodeType
    node_name: str  # 标签名（大写）
    node_value: str = ""  # 文本节点的内容
    
    # 属性
    attributes: Dict[str, str] = field(default_factory=dict)
    
    # 可见性和位置
    is_visible: Optional[bool] = None
    is_scrollable: Optional[bool] = None
    absolute_position: Optional[Dict[str, float]] = None  # x, y, width, height
    
    # 结构关系
    parent_node: Optional['DOMNode'] = None
    children_nodes: Optional[List['DOMNode']] = None
    
    # 框架相关（简化）
    target_id: str = ""
    frame_id: Optional[str] = None
    session_id: Optional[str] = None
    
    # 其他（简化）
    content_document: Optional['DOMNode'] = None
    shadow_root_type: Optional[str] = None
    shadow_roots: Optional[List['DOMNode']] = None
    ax_node: Optional[Dict] = None
    snapshot_node: Optional[Dict] = None
    
    # 缓存文本（用于 get_all_children_text）
    _cached_text: Optional[str] = None
    
    # 增强的语义化信息（v3.0）
    metadata: Dict[str, Any] = field(default_factory=dict)  # 元数据字典
    
    @property
    def type(self) -> Optional[str]:
        """组件类型（语义化，如"输入框"、"按钮"、"下拉框"）"""
        return self.metadata.get('type')
    
    @property
    def label(self) -> Optional[str]:
        """关联的label文本"""
        return self.metadata.get('label')
    
    @property
    def placeholder(self) -> Optional[str]:
        """Placeholder文本"""
        return self.metadata.get('placeholder')
    
    @property
    def options(self) -> List[Dict[str, Any]]:
        """下拉框选项列表"""
        return self.metadata.get('options', [])
    
    @property
    def state(self) -> Dict[str, bool]:
        """元素状态（可见性、可点击性、可编辑性等）"""
        return self.metadata.get('state', {})
    
    @property
    def context(self) -> Dict[str, Any]:
        """上下文信息（parentId、iframeId等）"""
        return self.metadata.get('context', {})
    
    @property
    def tag_name(self) -> str:
        """标签名（小写）"""
        return self.node_name.lower()
    
    @property
    def parent(self) -> Optional['DOMNode']:
        """父节点（兼容 browser-use）"""
        return self.parent_node
    
    @property
    def children(self) -> List['DOMNode']:
        """子节点列表（兼容 browser-use）"""
        return self.children_nodes or []
    
    def get_all_children_text(self, max_depth: int = 5) -> str:
        """
        获取所有子文本（兼容 browser-use 的方法）
        
        Args:
            max_depth: 最大深度
        
        Returns:
            所有子节点的文本内容
        """
        # 如果缓存了文本，直接返回
        if self._cached_text is not None:
            return self._cached_text
        
        # 如果是文本节点，返回节点值
        if self.node_type == NodeType.TEXT_NODE:
            return self.node_value
        
        # 递归收集子节点文本
        text_parts = []
        
        def collect_text(node: DOMNode, current_depth: int):
            if max_depth != -1 and current_depth > max_depth:
                return
            
            if node.node_type == NodeType.TEXT_NODE:
                text_parts.append(node.node_value)
            elif node.node_type == NodeType.ELEMENT_NODE:
                for child in node.children:
                    collect_text(child, current_depth + 1)
        
        collect_text(self, 0)
        result = '\n'.join(text_parts).strip()
        
        # 缓存结果
        self._cached_text = result
        return result


# 类型别名，兼容 browser-use
DOMSelectorMap = Dict[int, DOMNode]


@dataclass
class DOMState:
    """
    DOM 状态
    简化版的 SerializedDOMState
    """
    selector_map: DOMSelectorMap = field(default_factory=dict)
    root: Optional[DOMNode] = None
    _page_hash: Optional[str] = None  # 页面哈希值，用于增量更新
    _timestamp: Optional[float] = None  # 生成时间戳，用于缓存管理
    
    # 兼容 browser-use 的 _root 属性
    @property
    def _root(self) -> Optional[DOMNode]:
        """根节点（兼容 browser-use）"""
        return self.root
    
    def __len__(self) -> int:
        """元素数量"""
        return len(self.selector_map)
    
    def __getitem__(self, index: int) -> DOMNode:
        """通过索引获取元素"""
        return self.selector_map[index]
    
    def __contains__(self, index: int) -> bool:
        """检查索引是否存在"""
        return index in self.selector_map


# 类型别名，兼容 browser-use
SerializedDOMState = DOMState

