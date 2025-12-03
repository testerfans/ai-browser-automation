#!/usr/bin/env python3
"""
测试脚本：验证滚动操作识别修复
"""

import sys
import os

# 添加项目根目录到Python路径
sys.path.insert(0, os.path.abspath(os.path.dirname(__file__)))

from test_framework.strategies.recognition.rule_based import RuleBasedRecognition
from test_framework.models.action import ActionType


def test_scroll_recognition():
    """测试滚动操作识别"""
    print("=== 测试滚动操作识别 ===")
    
    recognizer = RuleBasedRecognition()
    test_cases = [
        "向上滚动到顶部",
        "向下滚动到底部",
        "向上滚动",
        "向下滚动",
        "滚动到顶部",
        "滚动到底部",
        "滚动页面"
    ]
    
    for step in test_cases:
        action_type, element_desc, value = recognizer._parse_intent(step)
        print(f"步骤: {step}")
        print(f"  识别类型: {action_type}")
        print(f"  元素描述: {element_desc}")
        print(f"  值: {value}")
        print(f"  ✅ 结果: {'通过' if action_type == ActionType.SCROLL_PAGE else '失败'}")
        print()


def test_click_recognition():
    """测试点击操作识别（验证之前的修复）"""
    print("=== 测试点击操作识别 ===")
    
    recognizer = RuleBasedRecognition()
    test_cases = [
        "点击 内容管理",
        "点击菜单 内容管理",
        "click 内容管理",
        "按 内容管理",
        "单击 内容管理"
    ]
    
    for step in test_cases:
        action_type, element_desc, value = recognizer._parse_intent(step)
        print(f"步骤: {step}")
        print(f"  识别类型: {action_type}")
        print(f"  元素描述: {element_desc}")
        print(f"  值: {value}")
        print(f"  ✅ 结果: {'通过' if action_type == ActionType.CLICK and element_desc == '内容管理' else '失败'}")
        print()


if __name__ == "__main__":
    test_scroll_recognition()
    test_click_recognition()
    print("=== 所有测试完成 ===")
