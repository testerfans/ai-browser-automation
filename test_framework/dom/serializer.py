"""
DOM序列化工具

负责DOM状态的序列化和保存
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

from test_framework.dom.models import DOMState, DOMNode

logger = logging.getLogger(__name__)


class DOMSerializer:
    """DOM序列化器"""
    
    def __init__(self, output_dir: Optional[Path] = None):
        """
        初始化DOM序列化器
        
        Args:
            output_dir: 输出目录（用于保存DOM快照）
        """
        self.output_dir = output_dir
    
    def serialize_dom_state(self, dom_state: DOMState) -> Dict[str, Any]:
        """
        序列化DOMState对象为字典
        
        Args:
            dom_state: DOMState对象
            
        Returns:
            序列化后的字典
        """
        if not dom_state or not dom_state.selector_map:
            return {"selector_map": {}, "total_elements": 0}
        
        # 序列化selector_map中的DOMNode对象
        serialized_map = {}
        for node_id, node in dom_state.selector_map.items():
            serialized_map[str(node_id)] = self.serialize_dom_node(node)
        
        return {
            "selector_map": serialized_map,
            "total_elements": len(dom_state.selector_map)
        }
    
    def serialize_dom_node(self, node: DOMNode, max_children: int = 10) -> Dict[str, Any]:
        """
        序列化DOMNode对象为字典
        
        Args:
            node: DOMNode对象
            max_children: 最大子节点数量（避免文件过大）
            
        Returns:
            序列化后的字典
        """
        if not node:
            return {}
        
        result = {
            "node_id": node.node_id,
            "backend_node_id": node.backend_node_id,
            "node_type": node.node_type.value if hasattr(node.node_type, 'value') else int(node.node_type),
            "node_name": node.node_name,
            "node_value": node.node_value,
            "attributes": node.attributes,
            "is_visible": node.is_visible,
            "is_scrollable": node.is_scrollable,
            "absolute_position": node.absolute_position,
            "target_id": node.target_id,
            "frame_id": node.frame_id,
            "session_id": node.session_id,
            "shadow_root_type": node.shadow_root_type,
            "metadata": node.metadata,
        }
        
        # 序列化子节点（递归，但限制深度避免循环引用）
        if node.children_nodes:
            result["children_nodes"] = [
                self.serialize_dom_node(child, max_children=0)  # 子节点不再展开子节点
                for child in node.children_nodes[:max_children]
            ]
        
        return result
    
    def save_dom_snapshot(
        self,
        dom_state: DOMState,
        case_name: str,
        step_number: int,
        step_text: str,
        output_dir: Path
    ) -> Optional[Path]:
        """
        保存DOM快照到文件
        
        Args:
            dom_state: DOMState对象
            case_name: 用例名称
            step_number: 步骤编号
            step_text: 步骤文本
            output_dir: 输出目录
            
        Returns:
            保存的文件路径，如果失败返回None
        """
        if not dom_state:
            return None
        
        try:
            # 生成文件名
            case_name_safe = self._sanitize_filename(case_name)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:-3]  # 包含毫秒
            filename = f"{case_name_safe}_step{step_number:02d}_{timestamp}.json"
            
            # 序列化DOM状态
            dom_dict = {
                "case_name": case_name,
                "step_number": step_number,
                "step_text": step_text,
                "timestamp": datetime.now().isoformat(),
                "dom_state": self.serialize_dom_state(dom_state)
            }
            
            # 保存到文件
            output_dir.mkdir(parents=True, exist_ok=True)
            dom_file_path = output_dir / filename
            with open(dom_file_path, 'w', encoding='utf-8') as f:
                json.dump(dom_dict, f, ensure_ascii=False, indent=2)
            
            logger.debug(f"✅ DOM快照已保存: {dom_file_path.name}")
            return dom_file_path
            
        except Exception as e:
            logger.warning(f"保存DOM快照失败: {e}")
            return None
    
    @staticmethod
    def _sanitize_filename(filename: str) -> str:
        """
        清理文件名，移除非法字符
        
        Args:
            filename: 原始文件名
            
        Returns:
            清理后的文件名
        """
        # 移除或替换非法字符
        safe_name = "".join(c for c in filename if c.isalnum() or c in (' ', '-', '_')).strip()
        safe_name = safe_name.replace(' ', '_')
        # 限制长度
        if len(safe_name) > 100:
            safe_name = safe_name[:100]
        return safe_name

