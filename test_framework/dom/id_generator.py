"""
data-test-id 确定性生成器

基于元素的稳定特征生成确定性的data-test-id，确保DOM无变化时ID一致
"""

import hashlib
import json
from typing import Dict, Any, Optional


def generate_deterministic_id(element_features: Dict[str, Any]) -> str:
    """
    生成确定性ID（基于元素稳定特征）
    
    Args:
        element_features: 元素的稳定特征字典
        
    Returns:
        data-test-id字符串，格式：test-{8位十六进制哈希值}
    """
    # 生成特征字符串（确保顺序一致）
    feature_string = json.dumps(element_features, sort_keys=True, ensure_ascii=False)
    
    # 计算哈希值（使用MD5，确保一致性）
    hash_obj = hashlib.md5(feature_string.encode('utf-8'))
    hash_hex = hash_obj.hexdigest()
    
    # 返回格式化的ID（取前8位）
    return f"test-{hash_hex[:8]}"


def collect_element_features(
    tag_name: str,
    element_id: str = "",
    class_names: list = None,
    attributes: Dict[str, str] = None,
    position: str = "",
    text_content: str = ""
) -> Dict[str, Any]:
    """
    收集元素的稳定特征
    
    Args:
        tag_name: 标签名（小写）
        element_id: ID属性（如果有）
        class_names: 类名列表（排序后取前3个）
        attributes: 关键属性字典（id、name、type、role等）
        position: 相对位置信息
        text_content: 文本内容（前20个字符）
        
    Returns:
        特征字典
    """
    # 处理类名（排序后取前3个，确保一致性）
    sorted_classes = sorted(class_names or [])[:3]
    
    # 处理关键属性（过滤空值）
    key_attributes = {}
    if attributes:
        for key in ['id', 'name', 'type', 'role']:
            if key in attributes and attributes[key]:
                key_attributes[key] = attributes[key]
    
    # 处理文本内容（前20个字符）
    text = (text_content or "").strip()[:20]
    
    return {
        'tag': tag_name.lower(),
        'id': element_id or '',
        'classes': ','.join(sorted_classes),
        'attributes': ','.join(f"{k}={v}" for k, v in sorted(key_attributes.items())),
        'position': position or '',
        'text': text
    }


def validate_data_test_id(
    existing_id: str,
    current_features: Dict[str, Any]
) -> bool:
    """
    验证data-test-id是否仍然有效
    
    Args:
        existing_id: 现有的data-test-id
        current_features: 当前元素的特征字典
        
    Returns:
        如果ID仍然有效返回True，否则返回False
    """
    if not existing_id or not existing_id.startswith('test-'):
        return False
    
    # 重新计算当前元素的ID
    current_id = generate_deterministic_id(current_features)
    
    # 比较是否一致
    return current_id == existing_id

