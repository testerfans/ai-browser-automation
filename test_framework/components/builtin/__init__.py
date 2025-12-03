"""
内置组件规则

提供各种UI框架的组件识别规则
"""

from test_framework.components.builtin.react_rules import get_react_rules
from test_framework.components.builtin.vue_rules import get_vue_rules
from test_framework.components.builtin.angular_rules import get_angular_rules


def get_all_builtin_rules():
    """
    获取所有内置组件规则
    
    Returns:
        所有内置组件规则的列表
    """
    rules = []
    
    # 添加React规则
    rules.extend(get_react_rules())
    
    # 添加Vue规则
    rules.extend(get_vue_rules())
    
    # 添加Angular规则
    rules.extend(get_angular_rules())
    
    return rules
