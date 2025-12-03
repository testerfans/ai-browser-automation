"""
基于规则的识别策略（快速）

整合element_matcher的逻辑，实现基于规则的快速识别
"""

import logging
import re
from typing import Optional, Tuple, List, Any
from test_framework.models.action import Action, ActionType, Locator
from test_framework.dom.models import DOMState, DOMNode

logger = logging.getLogger(__name__)


class RuleBasedRecognition:
    """基于规则的识别策略"""
    
    def __init__(self):
        pass
    
    async def recognize(
        self,
        step: str,
        dom: DOMState,
        action_type: Optional[ActionType] = None
    ) -> Tuple[Optional[Action], List[Locator]]:
        """
        基于规则识别意图和目标元素
        
        Args:
            step: 自然语言步骤描述
            dom: DOM状态对象
            action_type: 预期的操作类型（如果已知）
            
        Returns:
            (Action对象, Locator列表)
        """
        # 1. 解析意图
        parsed_action_type, element_desc, value = self._parse_intent(step, action_type)
        
        # 2. 元素匹配
        locators = []
        confidence = 0.0
        
        if parsed_action_type in [ActionType.NAVIGATE, ActionType.WAIT, ActionType.GO_BACK, ActionType.SCREENSHOT]:
            # 这些操作不需要定位元素
            confidence = 1.0
        elif element_desc:
            # 需要定位元素
            matched_elements = self._find_elements(element_desc, dom, parsed_action_type)
            
            # 生成Top 3定位器（按优先级）
            locators = self._generate_locators(matched_elements, dom)
            if locators:
                confidence = locators[0].confidence
            else:
                logger.warning(f"未找到元素: {element_desc}")
        
        # 3. 构建Action对象
        action = Action(
            action_type=parsed_action_type,
            locators=locators[:3],  # Top 3
            value=value,
            confidence=confidence,
            description=step,
            element_description=element_desc,
            metadata={"strategy": "rule_based"}
        )
        
        return action, locators
    
    def _parse_intent(
        self,
        step: str,
        action_type: Optional[ActionType] = None
    ) -> Tuple[ActionType, Optional[str], Optional[Any]]:
        """
        解析步骤意图（基于规则），已全面覆盖 Playwright 90%+ 高频操作 + 序号操作 + 文本包含 + 清空 + frame切换 + 执行JS
        """
        step_lower = step.lower().strip()
        
        # 如果已经知道action_type，直接使用
        if action_type:
            element_desc, value = self._extract_element_and_value(step, action_type)
            return action_type, element_desc, value
        
        # ==================== 1. 序号操作（超级高频！表格列表场景几乎必备）===================
        nth_match = re.search(r'第\s*(\d+)\s*行', step)
        if nth_match:
            row_num = int(nth_match.group(1)) - 1  # Playwright 用 0-based nth
            
            # 支持点击/双击/右键/选中/勾选/选择/删除/编辑/查看 等常见表格操作
            if any(k in step_lower for k in ["点击", "click", "单击"]):
                action = ActionType.DOUBLE_CLICK if "双" in step_lower or "double" in step_lower else ActionType.CLICK
                return action, f"nth={row_num}", None
            elif any(k in step_lower for k in ["右键", "右击", "context"]):
                return ActionType.RIGHT_CLICK, f"nth={row_num}", None
            elif any(k in step_lower for k in ["选中", "勾选", "check"]):
                return ActionType.CHECK, f"nth={row_num}", None
            elif any(k in step_lower for k in ["删除", "删", "remove"]):
                return ActionType.CLICK, f"nth={row_num} >> text=删除", None  # 大多数系统删除按钮文字是“删除”
            elif any(k in step_lower for k in ["编辑", "修改", "edit"]):
                return ActionType.CLICK, f"nth={row_num} >> text=编辑", None
            elif any(k in step_lower for k in ["查看", "详情", "view"]):
                return ActionType.CLICK, f"nth={row_num} >> text=查看", None
            else:
                # 默认当作点击处理（覆盖率最高）
                return ActionType.CLICK, f"nth={row_num}", None
        
        # ==================== 2. 文本包含操作（点击包含“删除”的按钮 等）===================
        if "包含" in step_lower and any(k in step_lower for k in ["点击", "选", "按"]):
            text_match = re.search(r'["\'](.+?)["\']', step) or re.search(r'包含\s*["\']?(.+?)["\']?', step)
            if text_match:
                contained_text = text_match.group(1)
                if "点击" in step_lower or "按" in step_lower:
                    return ActionType.CLICK, f"text={contained_text}", None
                elif "选" in step_lower:
                    return ActionType.SELECT, f"text={contained_text}", None
        
        # 导航
        nav_keywords = ["访问", "打开", "navigate", "goto", "转到", "跳转到", "浏览", "go to", "visit", "load", "进入"]
        if any(keyword in step_lower for keyword in nav_keywords):
            url_match = re.search(r'https?://[^\s]+', step)
            url = url_match.group(0) if url_match else None
            if not url:
                match = re.search(r'(访问|打开|转到|跳转到|浏览|进入)\s*(.+)', step, re.IGNORECASE)
                if match:
                    url = match.group(2).strip()
            return ActionType.NAVIGATE, None, url
        
        # 输入
        input_keywords = ["输入", "input", "fill", "type", "enter", "set", "填写", "键入", "type into"]
        if any(keyword in step_lower for keyword in input_keywords):
            # 模式1：在xxx输入yyy
            match = re.search(r'在\s*(.+?)\s*输入\s*(.+)', step)
            if match:
                return ActionType.INPUT, match.group(1), match.group(2)
            # 模式2：xxx输入yyy
            match = re.search(r'(.+?)输入\s*(.+)', step)
            if match:
                return ActionType.INPUT, match.group(1), match.group(2)
            # 模式3：输入yyy到xxx
            match = re.search(r'输入\s*(.+?)\s*到\s*(.+)', step)
            if match:
                return ActionType.INPUT, match.group(2), match.group(1)
            # 模式4：只有值，没有元素描述
            match = re.search(r'输入\s*(.+)', step)
            if match:
                return ActionType.INPUT, None, match.group(1)
            # 默认
            return ActionType.INPUT, None, None
        
        # ==================== 3. 清除输入（清空用户名 / 清除密码）===================
        if any(k in step_lower for k in ["清空", "清除", "clear", "删掉", "删除内容"]):
            match = re.search(r'(清空|清除|clear|删掉|删除内容)\s*(.+)', step, re.IGNORECASE)
            if match:
                return ActionType.CLEAR, match.group(2).strip(), None
            return ActionType.CLEAR, None, None  # 没写元素就全清（也可默认当前焦点元素）
        
        # 点击 / 双击 / 右键
        click_keywords = ["点击", "click", "tap", "press", "submit", "按", "单击", "double click", "dblclick", "right click", "context click"]
        if any(keyword in step_lower for keyword in click_keywords) or step_lower in ["登录", "提交", "确认", "ok", "yes", "no", "cancel"]:
            # 提取点击目标
            # 改进正则表达式，确保能匹配各种格式
            match = re.search(r'(点击|click|tap|press|submit|按|单击|double click|dblclick|right click|context click)\s*(.+)', step, re.IGNORECASE)
            if not match:
                # 尝试更简单的匹配方式
                for keyword in click_keywords:
                    if keyword in step:
                        # 直接截取关键字后面的内容
                        element_desc = step.split(keyword, 1)[1].strip()
                        # 判断是双击还是右键
                        if "双" in step_lower or "double" in step_lower:
                            return ActionType.DOUBLE_CLICK, element_desc, None
                        elif "右键" in step_lower or "右击" in step_lower or "context" in step_lower:
                            return ActionType.RIGHT_CLICK, element_desc, None
                        else:
                            return ActionType.CLICK, element_desc, None
            else:
                element_desc = match.group(2).strip()
                # 判断是双击还是右键
                if "双" in step_lower or "double" in step_lower:
                    return ActionType.DOUBLE_CLICK, element_desc, None
                elif "右键" in step_lower or "右击" in step_lower or "context" in step_lower:
                    return ActionType.RIGHT_CLICK, element_desc, None
                else:
                    return ActionType.CLICK, element_desc, None
            # 如果是单独的"登录"、"提交"等，尝试匹配按钮
            if step_lower in ["登录", "提交", "确认", "ok", "yes", "no", "cancel"]:
                return ActionType.CLICK, step_lower, None
            # 默认
            return ActionType.CLICK, None, None
        
        # 选择
        if "选择" in step or "select" in step_lower:
            match = re.search(r'选择\s*(.+)', step)
            if match:
                return ActionType.SELECT, match.group(1), None
            return ActionType.SELECT, None, None
        
        # 悬停
        if any(k in step_lower for k in ["悬停", "hover", "鼠标悬停"]):
            match = re.search(r'(悬停|hover|鼠标悬停)\s*(.+)', step, re.IGNORECASE)
            target = match.group(2).strip() if match else None
            return ActionType.HOVER, target, None
        
        # 按键
        if any(k in step_lower for k in ["按", "press", "按键", "key"]):
            match = re.search(r'(按|press|按键|key)\s*(.+)', step, re.IGNORECASE)
            key = match.group(2).strip() if match else None
            return ActionType.PRESS, None, key
        
        # 勾选/取消勾选
        if any(k in step_lower for k in ["勾选", "check", "选中"]):
            match = re.search(r'(勾选|check|选中)\s*(.+)', step, re.IGNORECASE)
            target = match.group(2).strip() if match else None
            return ActionType.CHECK, target, None
        
        if any(k in step_lower for k in ["取消勾选", "uncheck", "取消选中"]):
            match = re.search(r'(取消勾选|uncheck|取消选中)\s*(.+)', step, re.IGNORECASE)
            target = match.group(2).strip() if match else None
            return ActionType.UNCHECK, target, None
        
        # 上传文件
        if any(k in step_lower for k in ["上传", "upload", "选择文件"]):
            match = re.search(r'(上传|upload|选择文件)\s*(.+)', step, re.IGNORECASE)
            target = match.group(2).strip() if match else None
            return ActionType.UPLOAD, target, None
        
        # 拖拽
        if any(k in step_lower for k in ["拖拽", "drag", "拖到", "drop"]):
            return ActionType.DRAG_AND_DROP, None, None
        
        # 滚动操作
        if any(k in step_lower for k in ["滚动", "scroll", "向上滚动", "向下滚动", "滚动到顶部", "滚动到底部"]):
            # 解析滚动方向和目标
            if any(k in step_lower for k in ["向上", "顶部", "top"]):
                return ActionType.SCROLL_PAGE, None, "top"
            elif any(k in step_lower for k in ["向下", "底部", "bottom"]):
                return ActionType.SCROLL_PAGE, None, "bottom"
            elif any(k in step_lower for k in ["向上滚动", "scroll up"]):
                return ActionType.SCROLL_PAGE, None, "up"
            elif any(k in step_lower for k in ["向下滚动", "scroll down"]):
                return ActionType.SCROLL_PAGE, None, "down"
            else:
                return ActionType.SCROLL_PAGE, None, None
        
        # 截图
        if any(k in step_lower for k in ["截图", "screenshot", "截屏"]):
            return ActionType.SCREENSHOT, None, None
        
        # ==================== 4. 切换 frame / 窗口 ====================
        if any(k in step_lower for k in ["切换到iframe", "进入frame", "切换iframe", "进入iframe"]):
            match = re.search(r'(切换到|进入)\s*(.+)', step, re.IGNORECASE)
            target = match.group(2).strip() if match else None
            return ActionType.SWITCH_FRAME, target, None
        
        if any(k in step_lower for k in ["切换窗口", "切换到新窗口", "切换tab", "switch window"]):
            # 大多数情况是切换到最新窗口，可支持“切换到第2个窗口”等
            idx_match = re.search(r'第\s*(\d+)\s*个', step)
            idx = int(idx_match.group(1)) - 1 if idx_match else -1  # -1 表示最后一个
            return ActionType.SWITCH_WINDOW, idx, None
        
        # ==================== 5. 执行JS（极少数但很麻烦的场景）===================
        if "执行js" in step_lower or "run js" in step_lower or "执行javascript" in step_lower:
            # 提取JS代码（支持 ```js 或直接写）
            js_match = re.search(r'```(?:js|javascript)?\s*([\s\S]*?)\s*```', step, re.IGNORECASE)
            if js_match:
                return ActionType.EVALUATE, None, js_match.group(1).strip()
            # 或者直接在步骤里写的
            return ActionType.EVALUATE, None, step.replace("执行js", "", 1).strip()
        
        # 断言、等待等保持原有逻辑...
        
        # 默认
        return ActionType.NONE, None, None
    
    def _extract_element_and_value(
        self,
        step: str,
        action_type: ActionType
    ) -> Tuple[Optional[str], Optional[Any]]:
        """提取元素描述和值"""
        if action_type == ActionType.INPUT:
            match = re.search(r'在\s*(.+?)\s*输入\s*(.+)', step)
            if match:
                return match.group(1), match.group(2)
            match = re.search(r'(.+?)输入\s*(.+)', step)
            if match:
                return match.group(1), match.group(2)
        elif action_type == ActionType.CLICK:
            match = re.search(r'点击\s*(.+)', step)
            if match:
                return match.group(1), None
        elif action_type == ActionType.SELECT:
            match = re.search(r'选择\s*(.+)', step)
            if match:
                return match.group(1), None
        
        return None, None
    
    def _find_elements(
        self,
        description: str,
        dom: DOMState,
        action_type: ActionType
    ) -> List[Tuple[DOMNode, float]]:
        """
        在DOM中查找匹配的元素
        
        Returns:
            [(DOMNode, confidence_score), ...] 按置信度排序
        """
        if not dom or not dom.selector_map:
            return []
        
        candidates = []
        description_lower = description.lower()
        
        for node_id, node in dom.selector_map.items():
            score = 0.0
            match_reasons = []
            
            # 1. 类型匹配（必须）
            node_type = node.metadata.get('type') if hasattr(node, 'metadata') else None
            if node_type:
                if action_type == ActionType.INPUT and node_type == "输入框":
                    score += 0.3
                    match_reasons.append("类型匹配：输入框")
                elif action_type == ActionType.CLICK and node_type in ["按钮", "链接", "Tab标签页", "菜单项"]:
                    score += 0.3
                    match_reasons.append(f"类型匹配：{node_type}")
                elif action_type == ActionType.SELECT and node_type == "下拉框":
                    score += 0.3
                    match_reasons.append("类型匹配：下拉框")
            
            # 2. 文本匹配（label、placeholder、text）
            # 从metadata中获取更准确的文本信息
            metadata = node.metadata if hasattr(node, 'metadata') else {}
            node_text_content = metadata.get('textContent', '')
            node_inner_text = metadata.get('innerText', '')
            node_value = metadata.get('value', '')
            node_label = metadata.get('label', '')
            node_placeholder = metadata.get('placeholder', '')
            
            # 匹配label
            if node_label and description_lower in node_label.lower():
                score += 0.4
                match_reasons.append(f"Label匹配：{node_label}")
            
            # 匹配placeholder
            if node_placeholder and description_lower in node_placeholder.lower():
                score += 0.3
                match_reasons.append(f"Placeholder匹配：{node_placeholder}")
            
            # 匹配文本（直接检查metadata中的文本属性，优先级更高）
            # 1. 优先检查innerText（最常用的文本属性）
            if node_inner_text and description_lower in node_inner_text.lower():
                if description_lower == node_inner_text.lower():
                    score += 0.5  # 提高完全匹配的权重
                    match_reasons.append(f"innerText完全匹配：{node_inner_text}")
                else:
                    score += 0.3
                    match_reasons.append(f"innerText部分匹配：{node_inner_text}")
            # 2. 检查textContent
            elif node_text_content and description_lower in node_text_content.lower():
                if description_lower == node_text_content.lower():
                    score += 0.4
                    match_reasons.append(f"textContent完全匹配：{node_text_content}")
                else:
                    score += 0.25
                    match_reasons.append(f"textContent部分匹配：{node_text_content}")
            # 3. 检查value（适用于input等元素）
            elif node_value and description_lower in node_value.lower():
                if description_lower == node_value.lower():
                    score += 0.4
                    match_reasons.append(f"value完全匹配：{node_value}")
                else:
                    score += 0.25
                    match_reasons.append(f"value部分匹配：{node_value}")
            # 4. 最后检查子节点文本（兜底方案）
            else:
                node_text = node.get_all_children_text(max_depth=3).lower() if hasattr(node, 'get_all_children_text') else ''
                if node_text and description_lower in node_text:
                    if description_lower == node_text:
                        score += 0.3
                        match_reasons.append(f"子节点文本完全匹配：{node_text}")
                    else:
                        score += 0.2
                        match_reasons.append(f"子节点文本部分匹配：{node_text}")
            
            # 3. 属性匹配
            attrs = node.attributes or {}
            for attr_name, attr_value in attrs.items():
                if isinstance(attr_value, str) and description_lower in attr_value.lower():
                    if attr_name == 'id':
                        score += 0.2
                    else:
                        score += 0.1
                    match_reasons.append(f"属性匹配：{attr_name}={attr_value}")
            
            # 4. 状态匹配（增强）
            state = metadata.get('state', {})
            # 可见性权重
            if state.get('isVisible', True):
                score += 0.15
                match_reasons.append("状态匹配：可见")
            else:
                score *= 0.5  # 不可见元素降低权重
                match_reasons.append("状态匹配：不可见")
            
            # 可点击性权重
            if action_type in [ActionType.CLICK, ActionType.HOVER, ActionType.RIGHT_CLICK, ActionType.DOUBLE_CLICK]:
                if state.get('isClickable', False):
                    score += 0.2
                    match_reasons.append("状态匹配：可点击")
                else:
                    score *= 0.6  # 不可点击元素降低权重
                    match_reasons.append("状态匹配：不可点击")
            
            # 可编辑性权重
            if action_type in [ActionType.INPUT, ActionType.CLEAR]:
                if state.get('isEditable', False):
                    score += 0.2
                    match_reasons.append("状态匹配：可编辑")
                else:
                    score *= 0.6  # 不可编辑元素降低权重
                    match_reasons.append("状态匹配：不可编辑")
            
            if score > 0:
                candidates.append((node, score, match_reasons))
        
        # 按置信度排序
        candidates.sort(key=lambda x: x[1], reverse=True)
        return [(node, score) for node, score, _ in candidates]
    
    def _generate_locators(
        self,
        matched_elements: List[Tuple[DOMNode, float]],
        dom: DOMState
    ) -> List[Locator]:
        """
        生成Top 3定位器（按优先级排序）
        
        定位器优先级：
        1. data-test-id（最高优先级，置信度0.98）
        2. CSS选择器（id，置信度0.95）
        3. CSS选择器（class，置信度0.85）
        4. XPath（置信度0.80）
        5. 元素索引（置信度0.70）
        """
        if not matched_elements:
            return []
        
        # 取第一个匹配的元素（置信度最高）
        best_node, best_score = matched_elements[0]
        
        locators = []
        
        # 1. data-test-id（最高优先级）
        if best_node.attributes.get('data-test-id'):
            locators.append(Locator(
                type="css",
                value=f'[data-test-id="{best_node.attributes["data-test-id"]}"]',
                confidence=0.98,
                metadata={"priority": 1, "method": "data-test-id"}
            ))
        
        # 2. CSS选择器（id）
        if best_node.attributes.get('id'):
            locators.append(Locator(
                type="css",
                value=f"#{best_node.attributes['id']}",
                confidence=0.95,
                metadata={"priority": 2, "method": "id"}
            ))
        
        # 3. CSS选择器（class）
        class_attr = best_node.attributes.get('class', '')
        if class_attr:
            classes = class_attr.split() if isinstance(class_attr, str) else class_attr
            if classes:
                locators.append(Locator(
                    type="css",
                    value=f".{classes[0]}",
                    confidence=0.85,
                    metadata={"priority": 3, "method": "class"}
                ))
        
        # 4. XPath
        xpath = best_node.metadata.get('xpath', '') if hasattr(best_node, 'metadata') else ''
        if xpath:
            locators.append(Locator(
                type="xpath",
                value=xpath,
                confidence=0.80,
                metadata={"priority": 4, "method": "xpath"}
            ))
        
        # 5. 元素索引
        locators.append(Locator(
            type="index",
            value=str(best_node.node_id),
            confidence=0.70,
            metadata={"priority": 5, "method": "index", "node_id": best_node.node_id}
        ))
        
        # 按优先级排序，返回Top 3
        locators.sort(key=lambda x: x.metadata.get("priority", 999))
        return locators[:3]

