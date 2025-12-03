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
from test_framework.components.base import CustomComponentLibrary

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
    
    实现三层漏斗策略：
    1. 第一层：通用规则识别（快速）
    2. 第二层：DOM元素匹配（精准）
    3. 第三层：自定义组件库识别（复杂组件）
    """
    
    def __init__(self, llm: Optional[BaseLLM] = None, cache_size: int = 50, component_library: Optional[CustomComponentLibrary] = None):
        """
        初始化识别引擎
        
        Args:
            llm: LLM实例（用于LLM语义识别策略）
            cache_size: 缓存大小，默认50个元素
            component_library: 自定义组件库实例（用于复杂组件识别）
        """
        self.llm = llm
        self.rule_based = RuleBasedRecognition()
        self.component_library = component_library or CustomComponentLibrary()
        # 元素定位缓存，key为步骤+DOM哈希，value为Action对象
        self._locator_cache = {}  # key: str, value: Action
        self._cache_size = cache_size
    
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
        # 生成缓存键
        cache_key = self._generate_cache_key(step, dom)
        
        # 检查缓存
        if cache_key in self._locator_cache:
            logger.debug(f"使用缓存的定位结果: {cache_key}")
            return self._locator_cache[cache_key]
        
        # 根据策略执行识别
        if strategy == RecognitionStrategy.RULE_BASED:
            action = await self._recognize_rule_based(step, dom, context)
        elif strategy == RecognitionStrategy.LLM_SEMANTIC:
            action = await self._recognize_llm_semantic(step, dom, context)
        elif strategy == RecognitionStrategy.HYBRID:
            action = await self._recognize_hybrid(step, dom, context)
        else:
            raise ValueError(f"未知策略: {strategy}")
        
        # 保存到缓存（仅当置信度足够高时）
        if action.confidence > 0.7:
            self._add_to_cache(cache_key, action)
        
        return action
        
    def _generate_cache_key(self, step: str, dom: DOMState) -> str:
        """
        生成缓存键，基于步骤和DOM状态
        
        Args:
            step: 自然语言步骤描述
            dom: DOM状态对象
            
        Returns:
            缓存键字符串
        """
        # 使用DOM的页面哈希（如果有），否则生成一个简单的哈希
        import hashlib
        
        if hasattr(dom, '_page_hash'):
            dom_hash = dom._page_hash
        else:
            # 简单生成DOM哈希，基于元素数量和第一个元素的ID
            dom_elements = list(dom.selector_map.values())
            dom_signature = f"{len(dom_elements)}"
            if dom_elements:
                first_node = dom_elements[0]
                dom_signature += f"_{first_node.node_id}"
            dom_hash = hashlib.md5(dom_signature.encode()).hexdigest()
        
        # 结合步骤文本生成最终的缓存键
        cache_key = hashlib.md5(f"{step}_{dom_hash}".encode()).hexdigest()
        return cache_key
        
    def _add_to_cache(self, key: str, action: Action):
        """添加到缓存，实现简单的LRU淘汰机制"""
        if len(self._locator_cache) >= self._cache_size:
            # 移除第一个元素（简单的FIFO）
            self._locator_cache.pop(next(iter(self._locator_cache)))
        self._locator_cache[key] = action
    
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
        构建LLM提示词（优化Token消耗）
        
        Args:
            step: 自然语言步骤描述
            dom: DOM状态对象
            
        Returns:
            {"system": system_prompt, "user": user_prompt}
        """
        # 优化：仅提取可操作元素，减少Token消耗
        elements_info = []
        max_elements = 10  # 进一步减少元素数量
        
        # 操作类型到元素类型的映射，用于筛选最相关的元素
        action_element_map = {
            "输入": ["输入框", "文本域"],
            "点击": ["按钮", "链接", "Tab标签页", "菜单项"],
            "选择": ["下拉框", "复选框", "单选框"],
            "导航": [],
            "断言": []
        }
        
        # 提取步骤中的操作类型
        step_lower = step.lower()
        matched_action_type = ""
        for action in action_element_map:
            if action in step or action.lower() in step_lower:
                matched_action_type = action
                break
        
        # 筛选相关元素类型
        relevant_element_types = action_element_map.get(matched_action_type, [])
        
        for i, (node_id, node) in enumerate(list(dom.selector_map.items())):
            if not hasattr(node, 'metadata'):
                continue
                
            metadata = node.metadata or {}
            attrs = node.attributes or {}
            
            # 优化：仅提取关键信息，减少冗余
            element_type = metadata.get('type', '未知')
            
            # 仅处理可操作元素
            if element_type in ['未知', '文本']:
                continue
            
            # 优先处理相关元素类型
            if relevant_element_types and element_type not in relevant_element_types:
                continue
            
            element_info = {
                "node_id": node_id,
                "type": element_type,
                "text": (metadata.get('textContent') or metadata.get('innerText') or '')[:15],  # 进一步限制文本长度
                "label": (metadata.get('label') or metadata.get('ariaLabel') or '')[:15],  # 进一步限制文本长度
                "placeholder": (metadata.get('placeholder') or '')[:15],  # 进一步限制文本长度
                "data_test_id": attrs.get('data-test-id', '')[:15],  # 进一步限制长度
                "id": attrs.get('id', '')[:15],  # 进一步限制长度
            }
            
            # 优化：进一步简化元素描述，减少Token消耗
            desc_parts = [
                element_info['type'],
            ]
            
            # 仅添加最相关的属性
            if element_info["text"]:
                desc_parts.append(f"t:'{element_info['text']}'")
            elif element_info["label"]:
                desc_parts.append(f"l:'{element_info['label']}'")
            elif element_info["placeholder"]:
                desc_parts.append(f"p:'{element_info['placeholder']}'")
            
            # 仅添加唯一标识
            if element_info["data_test_id"]:
                desc_parts.append(f"tid:'{element_info['data_test_id']}'")
            elif element_info["id"]:
                desc_parts.append(f"id:'{element_info['id']}'")
            
            element_info["description"] = "|".join(desc_parts)
            elements_info.append(element_info)
            
            # 达到最大元素数量，停止
            if len(elements_info) >= max_elements:
                break
        
        # 优化：极致简化系统提示词，减少Token消耗
        system_prompt = """你是UI元素识别专家。根据步骤，从元素列表中选最匹配的元素。

操作类型:输入→输入框/文本域,点击→按钮/链接,选择→下拉框,导航→无需定位,断言→页面/元素

返回JSON:{{"action_type":"类型","element_description":"描述","value":"值","matched_node_id":节点ID,"confidence":0.0-1.0,"match_reason":"原因"}}"""
        
        # 优化：简化用户提示词，减少Token消耗
        elements_text = "\n".join([
            f"[{elem['node_id']}]{elem['description']}"
            for elem in elements_info
        ])
        
        user_prompt = f"步骤:{step}\n\n元素({len(elements_info)}):\n{elements_text}\n\n返回:"
        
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
        混合策略（三层漏斗）
        
        实现完整的三层漏斗策略：
        1. 第一层：规则识别（快速匹配）
        2. 第二层：DOM元素匹配 + 组件库识别（精准匹配）
        3. 第三层：LLM辅助识别（智能匹配，处理复杂场景）
        """
        # 1. 第一层：规则识别
        action = await self._recognize_rule_based(step, dom, context)
        
        # 如果规则识别置信度已经很高，直接返回
        if action.confidence >= 0.8:
            return action
        
        # 2. 第二层：DOM元素匹配 + 组件库识别
        logger.info(f"规则识别置信度较低({action.confidence:.2f})，使用DOM元素匹配和组件库识别")
        
        # 解析意图，获取操作类型和元素描述
        from test_framework.strategies.recognition.rule_based import RuleBasedRecognition
        rule_parser = RuleBasedRecognition()
        parsed_action_type, element_desc, value = rule_parser._parse_intent(step)
        
        # 尝试使用组件库识别增强结果
        if element_desc:
            enhanced_action = self._enhance_with_component_recognition(action, parsed_action_type, element_desc, dom)
            if enhanced_action.confidence > action.confidence:
                action = enhanced_action
                
        # 如果经过组件库增强后置信度已经很高，直接返回
        if action.confidence >= 0.8:
            return action
        
        # 3. 第三层：LLM辅助识别
        if self.llm:
            logger.info(f"DOM元素匹配置信度较低({action.confidence:.2f})，使用LLM辅助")
            llm_action = await self._recognize_llm_semantic(step, dom, context)
            if llm_action.confidence > action.confidence:
                return llm_action
        
        return action
    
    def _enhance_with_component_recognition(
        self,
        base_action: Action,
        action_type: ActionType,
        element_desc: str,
        dom: DOMState
    ) -> Action:
        """
        使用组件库识别增强基础Action
        
        利用组件库规则和DOM节点中的组件信息，增强识别结果
        
        Args:
            base_action: 基础Action对象
            action_type: 操作类型
            element_desc: 元素描述
            dom: DOM状态对象
            
        Returns:
            增强后的Action对象
        """
        best_confidence = base_action.confidence
        best_locators = base_action.locators
        
        # 遍历DOM节点，查找可能的组件匹配
        for node_id, node in dom.selector_map.items():
            metadata = node.metadata or {}
            
            # 检查节点是否已经包含组件信息
            component_type = metadata.get('type', '')
            component_confidence = metadata.get('confidence', 0.0)
            
            # 如果节点已经被识别为组件且置信度较高
            if component_type and component_confidence > best_confidence:
                # 生成定位器
                locators = self._generate_locators_from_node(node)
                if locators:
                    # 检查元素描述匹配
                    text_content = metadata.get('textContent', '') or metadata.get('text', '')
                    if element_desc in text_content or element_desc in component_type:
                        # 更新最佳匹配
                        best_confidence = component_confidence
                        best_locators = locators
        
        # 如果找到更好的匹配，返回增强后的Action
        if best_confidence > base_action.confidence:
            logger.info(f"组件库识别增强了置信度: {base_action.confidence:.2f} → {best_confidence:.2f}")
            return Action(
                action_type=base_action.action_type,
                locators=best_locators[:3],
                value=base_action.value,
                confidence=best_confidence,
                description=base_action.description,
                element_description=base_action.element_description,
                metadata={
                    **base_action.metadata,
                    "strategy": "hybrid_component_enhanced",
                    "component_library_used": True
                }
            )
        
        # 否则返回原始Action
        return base_action
