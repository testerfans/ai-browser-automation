"""
通用识别引擎（v3.0架构）

识别意图和目标元素，生成Action对象
支持多策略：规则匹配、LLM语义匹配、混合策略
"""

import logging
from typing import Optional, Dict, Any, List
from enum import Enum

from test_framework.models.action import Action, ActionType, Locator
from test_framework.dom.models import DOMState, DOMNode
from test_framework.llm.base import BaseLLM
from test_framework.strategies.recognition.rule_based import RuleBasedRecognition

logger = logging.getLogger(__name__)


class RecognitionStrategy(str, Enum):
    """识别策略"""
    RULE_BASED = "rule_based"  # 基于规则（快速）
    LLM_SEMANTIC = "llm_semantic"  # LLM语义匹配（准确）
    HYBRID = "hybrid"  # 混合策略（规则优先，LLM降级）


class RecognitionEngine:
    """
    通用识别引擎
    
    职责：识别意图和目标元素，生成Action对象
    输入：自然语言步骤 + 清洗后的DOM
    输出：Action对象（包含Top 3定位器）
    """
    
    def __init__(self, llm: Optional[BaseLLM] = None):
        """
        初始化识别引擎
        
        Args:
            llm: LLM实例（用于LLM语义识别策略）
        """
        self.llm = llm
        self.rule_based = RuleBasedRecognition()
    
    async def recognize(
        self,
        step: str,
        dom: DOMState,
        strategy: RecognitionStrategy = RecognitionStrategy.HYBRID,
        context: Optional[Dict[str, Any]] = None
    ) -> Action:
        """
        识别意图和目标元素
        
        Args:
            step: 自然语言步骤描述
            dom: DOM状态对象（已清洗）
            strategy: 识别策略
            context: 可选的执行上下文
            
        Returns:
            Action: 识别出的动作对象（包含Top 3定位器）
        """
        if strategy == RecognitionStrategy.RULE_BASED:
            return await self._recognize_rule_based(step, dom, context)
        elif strategy == RecognitionStrategy.LLM_SEMANTIC:
            return await self._recognize_llm_semantic(step, dom, context)
        elif strategy == RecognitionStrategy.HYBRID:
            return await self._recognize_hybrid(step, dom, context)
        else:
            raise ValueError(f"未知策略: {strategy}")
    
    async def _recognize_rule_based(
        self,
        step: str,
        dom: DOMState,
        context: Optional[Dict[str, Any]]
    ) -> Action:
        """基于规则的识别（快速）"""
        action, locators = await self.rule_based.recognize(step, dom)
        return action
    
    async def _recognize_llm_semantic(
        self,
        step: str,
        dom: DOMState,
        context: Optional[Dict[str, Any]]
    ) -> Action:
        """
        LLM语义识别（准确）
        
        使用LLM理解自然语言步骤，并从DOM中匹配最合适的元素
        """
        if not self.llm:
            logger.warning("LLM未初始化，降级到规则识别")
            return await self._recognize_rule_based(step, dom, context)
        
        try:
            # 1. 构建LLM提示词（包含步骤和DOM元素信息）
            prompt = self._build_llm_prompt(step, dom)
            
            # 2. 调用LLM
            from test_framework.llm.messages import SystemMessage, UserMessage
            response = await self.llm.ainvoke([
                SystemMessage(content=prompt["system"]),
                UserMessage(content=prompt["user"])
            ])
            
            # 3. 解析LLM响应
            action = self._parse_llm_response(response, step, dom)
            
            return action
            
        except Exception as e:
            logger.warning(f"LLM语义识别失败: {e}，降级到规则识别")
            return await self._recognize_rule_based(step, dom, context)
    
    def _build_llm_prompt(self, step: str, dom: DOMState) -> Dict[str, str]:
        """
        构建LLM提示词
        
        Args:
            step: 自然语言步骤描述
            dom: DOM状态对象
            
        Returns:
            {"system": system_prompt, "user": user_prompt}
        """
        # 提取DOM元素信息（限制数量，避免Token过多）
        elements_info = []
        max_elements = 20  # 限制元素数量
        
        for i, (node_id, node) in enumerate(list(dom.selector_map.items())[:max_elements]):
            if not hasattr(node, 'metadata'):
                continue
                
            metadata = node.metadata or {}
            attrs = node.attributes or {}
            
            # 提取关键信息
            element_info = {
                "node_id": node_id,
                "type": metadata.get('type', '未知'),
                "tag": node.node_name.lower() if node.node_name else '',
                "label": metadata.get('label') or metadata.get('ariaLabel') or '',
                "placeholder": metadata.get('placeholder') or '',
                "text": metadata.get('textContent') or metadata.get('innerText') or '',
                "id": attrs.get('id', ''),
                "data_test_id": attrs.get('data-test-id', ''),
                "class": ' '.join(attrs.get('class', '').split()[:3]) if attrs.get('class') else '',
                "state": metadata.get('state', {}),
                "options": metadata.get('options', [])[:5]  # 限制选项数量
            }
            
            # 构建元素描述字符串
            desc_parts = []
            if element_info["type"] != "未知":
                desc_parts.append(f"类型: {element_info['type']}")
            if element_info["label"]:
                desc_parts.append(f"标签: {element_info['label']}")
            if element_info["placeholder"]:
                desc_parts.append(f"占位符: {element_info['placeholder']}")
            if element_info["text"]:
                desc_parts.append(f"文本: {element_info['text'][:30]}")
            if element_info["id"]:
                desc_parts.append(f"ID: {element_info['id']}")
            if element_info["data_test_id"]:
                desc_parts.append(f"测试ID: {element_info['data_test_id']}")
            if element_info["options"]:
                options_text = ', '.join([opt.get('text', '') for opt in element_info['options']])
                desc_parts.append(f"选项: {options_text}")
            
            element_info["description"] = " | ".join(desc_parts)
            elements_info.append(element_info)
        
        # 构建系统提示词
        system_prompt = """你是一个智能UI元素识别助手。你的任务是根据自然语言步骤描述，从页面DOM元素中找到最匹配的元素。

【操作类型识别】
- 输入操作：包含"输入"、"input"、"fill"等关键词，需要找到输入框元素
- 点击操作：包含"点击"、"click"等关键词，需要找到按钮、链接等可点击元素
- 选择操作：包含"选择"、"select"等关键词，需要找到下拉框或选项元素
- 导航操作：包含"访问"、"打开"、"navigate"等关键词，通常不需要定位元素
- 断言操作：包含"断言"、"检查"、"验证"、"页面包含"、"页面存在"等关键词

【匹配原则】
1. 优先匹配元素类型（输入框、按钮、下拉框等）
2. 其次匹配文本内容（label、placeholder、文本内容）
3. 考虑语义相似性（如"登录"可以匹配"登录按钮"、"登录链接"等）
4. 考虑上下文信息（如"用户名"通常匹配输入框，"提交"通常匹配按钮）

【返回格式】
请返回JSON格式：
{
    "action_type": "操作类型（click/input/select/navigate/assert等）",
    "element_description": "元素描述（从步骤中提取）",
    "value": "操作值（如果有，如输入的内容、选择的选项等）",
    "matched_node_id": 匹配的节点ID（从提供的元素列表中选择）,
    "confidence": 0.0-1.0的置信度,
    "match_reason": "匹配原因说明"
}

如果无法匹配到元素，返回：
{
    "action_type": "none",
    "confidence": 0.0,
    "match_reason": "无法匹配的原因"
}"""
        
        # 构建用户提示词
        elements_text = "\n".join([
            f"{i+1}. [{elem['node_id']}] {elem['description']}"
            for i, elem in enumerate(elements_info)
        ])
        
        user_prompt = f"""请分析以下自然语言步骤，并从页面元素中找到最匹配的元素：

【步骤描述】
{step}

【页面元素列表】（共{len(elements_info)}个元素）
{elements_text}

请返回JSON格式的识别结果。"""
        
        return {
            "system": system_prompt,
            "user": user_prompt
        }
    
    def _parse_llm_response(
        self,
        response,
        step: str,
        dom: DOMState
    ) -> Action:
        """
        解析LLM响应，生成Action对象
        
        Args:
            response: LLM响应对象
            step: 原始步骤描述
            dom: DOM状态对象
            
        Returns:
            Action对象
        """
        import json
        import re
        
        try:
            # 提取响应内容
            content = response.content if hasattr(response, 'content') else str(response)
            
            # 尝试提取JSON
            json_match = re.search(r'\{[^{}]*(?:\{[^{}]*\}[^{}]*)*\}', content, re.DOTALL)
            if not json_match:
                logger.warning("LLM响应中未找到JSON，尝试直接解析")
                # 尝试直接解析整个内容
                try:
                    parsed = json.loads(content)
                except:
                    raise ValueError("无法解析LLM响应为JSON")
            else:
                parsed = json.loads(json_match.group(0))
            
            # 提取识别结果
            action_type_str = parsed.get('action_type', 'none')
            element_desc = parsed.get('element_description', '')
            value = parsed.get('value')
            matched_node_id = parsed.get('matched_node_id')
            confidence = float(parsed.get('confidence', 0.0))
            match_reason = parsed.get('match_reason', '')
            
            # 转换为ActionType
            try:
                action_type = ActionType(action_type_str)
            except ValueError:
                action_type = ActionType.NONE
                confidence = 0.0
            
            # 生成定位器
            locators = []
            if matched_node_id is not None and matched_node_id in dom.selector_map:
                node = dom.selector_map[matched_node_id]
                locators = self._generate_locators_from_node(node)
            
            # 构建Action对象
            action = Action(
                action_type=action_type,
                locators=locators[:3],  # Top 3
                value=value,
                confidence=confidence,
                description=step,
                element_description=element_desc,
                metadata={
                    "strategy": "llm_semantic",
                    "match_reason": match_reason,
                    "matched_node_id": matched_node_id
                }
            )
            
            logger.info(f"LLM识别结果: {action_type} - {element_desc} (置信度: {confidence:.2f}, 原因: {match_reason})")
            
            return action
            
        except Exception as e:
            logger.warning(f"解析LLM响应失败: {e}，返回低置信度Action")
            # 返回低置信度Action
            return Action(
                action_type=ActionType.NONE,
                locators=[],
                confidence=0.0,
                description=step,
                metadata={"strategy": "llm_semantic", "error": str(e)}
            )
    
    def _generate_locators_from_node(self, node: DOMNode) -> List[Locator]:
        """
        从DOM节点生成定位器（Top 3）
        
        Args:
            node: DOM节点对象
            
        Returns:
            Locator列表（按优先级排序）
        """
        locators = []
        attrs = node.attributes or {}
        metadata = node.metadata if hasattr(node, 'metadata') else {}
        
        # 1. data-test-id（最高优先级）
        if attrs.get('data-test-id'):
            locators.append(Locator(
                type="css",
                value=f'[data-test-id="{attrs["data-test-id"]}"]',
                confidence=0.98,
                metadata={"priority": 1, "method": "data-test-id"}
            ))
        
        # 2. CSS选择器（id）
        if attrs.get('id'):
            locators.append(Locator(
                type="css",
                value=f"#{attrs['id']}",
                confidence=0.95,
                metadata={"priority": 2, "method": "id"}
            ))
        
        # 3. CSS选择器（class）
        class_attr = attrs.get('class', '')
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
        xpath = metadata.get('xpath', '')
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
            value=str(node.node_id),
            confidence=0.70,
            metadata={"priority": 5, "method": "index", "node_id": node.node_id}
        ))
        
        # 按优先级排序，返回Top 3
        locators.sort(key=lambda x: x.metadata.get("priority", 999))
        return locators[:3]
    
    async def _recognize_hybrid(
        self,
        step: str,
        dom: DOMState,
        context: Optional[Dict[str, Any]]
    ) -> Action:
        """
        混合策略（规则优先，LLM降级）
        
        1. 先尝试规则识别
        2. 如果置信度较低，使用LLM辅助
        """
        # 先尝试规则识别
        action = await self._recognize_rule_based(step, dom, context)
        
        # 如果置信度较低且LLM可用，使用LLM辅助
        if action.confidence < 0.7 and self.llm:
            logger.info(f"规则识别置信度较低({action.confidence:.2f})，使用LLM辅助")
            llm_action = await self._recognize_llm_semantic(step, dom, context)
            if llm_action.confidence > action.confidence:
                return llm_action
        
        return action
