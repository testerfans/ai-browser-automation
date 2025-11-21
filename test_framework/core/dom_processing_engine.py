"""
DOM处理引擎（v3.0架构）

实现三层漏斗策略：通用规则 → LLM辅助 → 自定义组件库
"""

import logging
from typing import Optional, Dict, Any, List
from enum import Enum
from playwright.async_api import Page

from test_framework.dom.models import DOMState, DOMNode, NodeType, DOMSelectorMap
# DOM提取脚本在extractor.py中定义
try:
    from test_framework.dom.extractor import DOM_EXTRACTION_SCRIPT
except ImportError:
    DOM_EXTRACTION_SCRIPT = None
from test_framework.llm.base import BaseLLM
from test_framework.components.base import CustomComponentLibrary, ComponentMatchResult

logger = logging.getLogger(__name__)


class DOMStrategy(str, Enum):
    """DOM处理策略"""
    INTERACTIVE = "interactive"  # 仅可交互元素（操作场景）
    ALL_VISIBLE = "all_visible"  # 所有可见元素（断言场景）
    TEXT_ONLY = "text_only"  # 仅文本内容（文本提取场景）
    COMPRESSED = "compressed"  # 压缩模式（减少Token消耗）


class DOMProcessingEngine:
    """
    DOM处理引擎（三层漏斗策略）
    
    职责：
    1. 所有DOM元素的提取、清洗、压缩等处理
    2. 三层漏斗策略：通用规则 → LLM辅助 → 自定义组件库
    3. data-test-id注入（在提取之前，确定性生成）
    4. 元素高亮（如果启用）
    """
    
    def __init__(
        self,
        component_library: Optional[CustomComponentLibrary] = None,
        llm: Optional[BaseLLM] = None,
        highlight_elements: bool = True
    ):
        """
        初始化DOM处理引擎
        
        Args:
            component_library: 自定义组件库（第三层漏斗）
            llm: LLM实例（第二层漏斗，用于辅助识别）
            highlight_elements: 是否启用元素高亮（从配置文件读取）
        """
        self.component_library = component_library or CustomComponentLibrary()
        self.llm = llm
        self.highlight_elements = highlight_elements
    
    async def process(
        self,
        page: Page,
        strategy: DOMStrategy = DOMStrategy.INTERACTIVE,
        max_elements: int = 1000,
        wait_for_stable: bool = True
    ) -> DOMState:
        """
        处理当前页面并返回DOM状态
        
        三层漏斗流程：
        1. 第一层：通用规则识别（在JavaScript中完成）
        2. 第二层：LLM辅助识别（在Python中处理置信度较低的元素）
        3. 第三层：自定义组件库（在JavaScript中完成）
        
        Args:
            page: Playwright Page对象
            strategy: DOM处理策略
            max_elements: 最大元素数量（用于性能优化）
            wait_for_stable: 是否等待DOM稳定（默认True，等待网络空闲和DOM变化完成）
            
        Returns:
            DOMState: DOM状态对象（包含增强的DOM节点）
        """
        if not page:
            return DOMState(selector_map={})
        
        try:
            # 等待DOM稳定（如果启用）
            if wait_for_stable:
                await self._wait_for_dom_stable(page)
            # 获取组件库规则（用于JavaScript）
            component_rules = self.component_library.get_rules_for_js()
            
            # 在JavaScript中执行DOM提取（包含三层漏斗策略）
            # 使用完整的DOM_EXTRACTION_SCRIPT，包含正确的data-test-id生成逻辑
            if DOM_EXTRACTION_SCRIPT:
                # 使用完整的DOM_EXTRACTION_SCRIPT（包含确定性ID生成）
                params = {
                    'strategy': strategy.value,
                    'maxElements': max_elements,
                    'highlightEnabled': self.highlight_elements,
                    'componentLibraryRules': component_rules
                }
                elements_data = await page.evaluate(
                    f"""
                    (params) => {{
                        {DOM_EXTRACTION_SCRIPT}
                        return ({DOM_EXTRACTION_SCRIPT})(params.strategy, params.maxElements, params.highlightEnabled, params.componentLibraryRules);
                    }}
                    """,
                    params
                )
            else:
                # 如果DOM_EXTRACTION_SCRIPT未导入，使用简化版本（但应尽快修复）
                logger.warning("DOM_EXTRACTION_SCRIPT未导入，使用简化版本（data-test-id可能不正确）")
                extraction_script = """
                (strategy, maxElements, highlightEnabled, componentLibraryRules) => {
                    const result = [];
                    const selector = strategy === 'interactive' 
                        ? 'a[href], button, input, select, textarea, [role="button"], [role="link"]'
                        : '*';
                    const elements = document.querySelectorAll(selector);
                    for (let i = 0; i < Math.min(elements.length, maxElements); i++) {
                        const el = elements[i];
                        const rect = el.getBoundingClientRect();
                        if (rect.width === 0 || rect.height === 0) continue;
                        if (rect.top > window.innerHeight + 2000) continue;
                        
                        // ⚠️ 警告：这是临时方案，应使用generateDeterministicId
                        const dataTestId = `test-${i}-${el.tagName.toLowerCase()}`;
                        if (!el.getAttribute('data-test-id')) {
                            el.setAttribute('data-test-id', dataTestId);
                        }
                        
                        const tagName = el.tagName.toLowerCase();
                        let componentType = '按钮';
                        if (tagName === 'input') {
                            const type = el.type || 'text';
                            if (['text', 'password', 'email', 'number', 'tel'].includes(type)) {
                                componentType = '输入框';
                            }
                        } else if (tagName === 'select') {
                            componentType = '下拉框';
                        } else if (tagName === 'a') {
                            componentType = '链接';
                        }
                        
                        let label = null;
                        if (el.id) {
                            const labelEl = document.querySelector(`label[for="${el.id}"]`);
                            if (labelEl) label = labelEl.textContent.trim();
                        }
                        const parentLabel = el.closest('label');
                        if (!label && parentLabel) {
                            label = parentLabel.textContent.trim();
                        }
                        
                        result.push({
                            tagName: tagName,
                            className: Array.from(el.classList),
                            type: componentType,
                            text: label || el.placeholder || el.textContent || el.value || '',
                            textContent: el.textContent || el.value || '',
                            placeholder: el.placeholder || null,
                            label: label,
                            value: el.value || null,
                            attributes: { 
                                id: el.id || '', 
                                class: el.className || '',
                                'data-test-id': el.getAttribute('data-test-id') || dataTestId
                            },
                            state: { 
                                isVisible: rect.width > 0 && rect.height > 0, 
                                isClickable: true,
                                isEditable: tagName === 'input' || tagName === 'textarea'
                            },
                            options: [],
                            context: { parentId: null, backendNodeId: i },
                            xpath: '',
                            confidence: 0.8,
                            source: 'generic',
                            meta: { index: i }
                        });
                    }
                    return result;
                }
                """
                params = {
                    'strategy': strategy.value,
                    'maxElements': max_elements,
                    'highlightEnabled': self.highlight_elements,
                    'componentLibraryRules': component_rules
                }
                elements_data = await page.evaluate(
                    f"""
                    (params) => {{
                        {extraction_script}
                        return ({extraction_script})(params.strategy, params.maxElements, params.highlightEnabled, params.componentLibraryRules);
                    }}
                    """,
                    params
                )
            
            # 第二层：LLM辅助识别（处理置信度较低的元素）
            processed_elements = []
            low_confidence_elements = []
            
            for elem_data in elements_data:
                confidence = elem_data.get('confidence', 0)
                source = elem_data.get('source', 'generic')
                
                # 第一层：通用规则（置信度足够高，直接使用）
                if confidence >= 0.8 or source == 'custom':
                    processed_elements.append(elem_data)
                    continue
                
                # 第二层：LLM辅助（置信度较低时）
                if confidence >= 0.5 and confidence < 0.8 and self.llm:
                    low_confidence_elements.append(elem_data)
                else:
                    # 置信度太低，使用通用规则结果
                    processed_elements.append(elem_data)
            
            # 批量处理LLM辅助识别
            if low_confidence_elements and self.llm:
                llm_results = await self._batch_llm_assist(low_confidence_elements, page)
                for elem_data, llm_result in zip(low_confidence_elements, llm_results):
                    if llm_result and llm_result.confidence >= 0.7:
                        processed_elements.append({
                            **elem_data,
                            'type': llm_result.component_type,
                            'confidence': llm_result.confidence,
                            'source': 'llm'
                        })
                    else:
                        # LLM也无法识别，使用通用规则结果（低置信度）
                        processed_elements.append(elem_data)
            
            # 构建DOMState
            return self._build_dom_state(processed_elements)
            
        except Exception as e:
            logger.error(f"DOM处理失败: {e}", exc_info=True)
            return DOMState(selector_map={})
    
    async def _wait_for_dom_stable(self, page: Page, timeout: int = 5000):
        """
        等待DOM稳定（网络空闲 + DOM变化完成）
        
        使用多种策略确保DOM完全稳定：
        1. 等待网络空闲（networkidle）
        2. 等待DOM变化完成（MutationObserver）
        3. 固定等待（作为兜底）
        
        Args:
            page: Playwright Page对象
            timeout: 超时时间（毫秒，默认5000ms）
        """
        try:
            # 策略1：等待网络空闲（最多2秒）
            try:
                await page.wait_for_load_state("networkidle", timeout=2000)
            except Exception:
                # 如果networkidle超时，继续执行（可能页面有持续的网络请求）
                logger.debug("networkidle等待超时，继续执行")
            
            # 策略2：等待DOM稳定（使用MutationObserver检测DOM变化）
            await page.evaluate("""
                () => {
                    return new Promise((resolve) => {
                        let timeoutId;
                        let mutationCount = 0;
                        
                        const observer = new MutationObserver(() => {
                            mutationCount++;
                            clearTimeout(timeoutId);
                            
                            // 如果500ms内没有新的DOM变化，认为DOM已稳定
                            timeoutId = setTimeout(() => {
                                observer.disconnect();
                                resolve();
                            }, 500);
                        });
                        
                        // 开始观察
                        observer.observe(document.body, {
                            childList: true,
                            subtree: true,
                            attributes: true,
                            attributeOldValue: false
                        });
                        
                        // 初始超时（如果500ms内没有任何变化，也认为稳定）
                        timeoutId = setTimeout(() => {
                            observer.disconnect();
                            resolve();
                        }, 500);
                    });
                }
            """)
            
            # 策略3：固定等待（确保动画和过渡效果完成）
            await page.wait_for_timeout(200)  # 200ms固定等待
            
            logger.debug("✅ DOM已稳定")
            
        except Exception as e:
            logger.warning(f"等待DOM稳定时出错: {e}，继续执行")
    
    async def _batch_llm_assist(
        self,
        elements_data: List[Dict[str, Any]],
        page: Page
    ) -> List[Optional[ComponentMatchResult]]:
        """
        LLM辅助识别（第二层漏斗）
        
        批量处理置信度较低的元素，通过LLM进行语义理解
        
        Args:
            elements_data: 元素数据列表
            page: Playwright Page对象
            
        Returns:
            ComponentMatchResult列表
        """
        if not self.llm:
            return [None] * len(elements_data)
        
        results = []
        
        for elem_data in elements_data:
            try:
                # 提取元素的HTML结构和上下文
                element_ref = elem_data.get('element_ref')  # 注意：需要从JavaScript传递元素引用
                
                # 由于无法直接传递DOM元素，我们使用已有的元素信息
                # 确保所有值都不是None，避免subscriptable错误
                classes = elem_data.get('className') or []
                if not isinstance(classes, list):
                    classes = []
                
                attributes = elem_data.get('attributes') or {}
                if not isinstance(attributes, dict):
                    attributes = {}
                
                text = elem_data.get('text') or ''
                if not isinstance(text, str):
                    text = str(text) if text is not None else ''
                
                element_info = {
                    'tag': elem_data.get('tagName') or '',
                    'classes': classes,
                    'attributes': attributes,
                    'text': text,
                    'label': elem_data.get('label') or '',
                    'placeholder': elem_data.get('placeholder') or ''
                }
                
                # 安全地构建类名字符串
                classes_str = ', '.join(element_info['classes'][:5]) if element_info['classes'] else '无'
                
                # 安全地构建属性字符串
                attrs_items = list(element_info['attributes'].items())[:5] if element_info['attributes'] else []
                attrs_str = ', '.join(f"{k}={v}" for k, v in attrs_items) if attrs_items else '无'
                
                # 构建LLM提示词
                prompt = f"""
分析以下HTML元素，识别其组件类型。

元素信息：
- 标签名：{element_info['tag']}
- 类名：{classes_str}
- 属性：{attrs_str}
- 文本：{element_info['text'][:50] if element_info['text'] else '无'}
- Label：{element_info['label'] or '无'}
- Placeholder：{element_info['placeholder'] or '无'}

请返回组件类型（如：输入框、按钮、下拉框、级联选择器、日期范围选择器、Tab标签页等）和置信度（0.0-1.0）。

返回格式（JSON）：
{{
    "component_type": "组件类型",
    "confidence": 0.0-1.0
}}
"""
                
                # 调用LLM
                from test_framework.llm.messages import UserMessage
                response = await self.llm.ainvoke([UserMessage(content=prompt)])
                
                # 解析LLM响应
                import json
                try:
                    # 尝试从响应中提取JSON
                    content = response.content if hasattr(response, 'content') else str(response)
                    # 提取JSON部分
                    json_match = None
                    if isinstance(content, str):
                        # 尝试找到JSON对象
                        import re
                        json_match = re.search(r'\{[^{}]*"component_type"[^{}]*\}', content)
                    
                    if json_match:
                        parsed = json.loads(json_match.group(0))
                        results.append(ComponentMatchResult(
                            component_type=parsed.get('component_type', '未知'),
                            confidence=float(parsed.get('confidence', 0.7)),
                            source='llm'
                        ))
                    else:
                        # 降级：使用通用规则的结果
                        results.append(None)
                except Exception as e:
                    logger.warning(f"LLM响应解析失败: {e}")
                    results.append(None)
                    
            except Exception as e:
                logger.warning(f"LLM辅助识别失败: {e}")
                results.append(None)
        
        return results
    
    def _build_dom_state(self, elements_data: List[Dict[str, Any]]) -> DOMState:
        """
        构建DOMState对象
        
        Args:
            elements_data: 元素数据列表（从JavaScript提取）
            
        Returns:
            DOMState对象
        """
        selector_map: DOMSelectorMap = {}
        
        for elem_data in elements_data:
            try:
                # 创建DOMNode对象
                node = self._create_dom_node(elem_data)
                if node:
                    selector_map[node.node_id] = node
            except Exception as e:
                logger.warning(f"创建DOMNode失败: {e}")
                continue
        
        logger.debug(f"✅ DOMProcessingEngine: 提取到 {len(selector_map)} 个元素")
        
        return DOMState(selector_map=selector_map, root=None)
    
    def _create_dom_node(self, elem_data: Dict[str, Any]) -> Optional[DOMNode]:
        """
        从元素数据创建DOMNode对象
        
        Args:
            elem_data: 元素数据字典
            
        Returns:
            DOMNode对象
        """
        try:
            node_id = elem_data.get('meta', {}).get('index', 0)
            backend_node_id = elem_data.get('context', {}).get('backendNodeId', node_id)
            
            # 创建文本节点
            text_content = elem_data.get('textContent') or elem_data.get('text') or ''
            text_node = DOMNode(
                node_id=node_id * 10000,
                backend_node_id=node_id * 10000,
                node_type=NodeType.TEXT_NODE,
                node_name='#text',
                node_value=text_content[:500],
                attributes={},
                is_visible=True,
            )
            
            # 创建元素节点
            attributes = elem_data.get('attributes', {})
            # 确保data-test-id在attributes中
            if 'dataTestId' in elem_data:
                attributes['data-test-id'] = elem_data['dataTestId']
            
            node = DOMNode(
                node_id=node_id,
                backend_node_id=backend_node_id,
                node_type=NodeType.ELEMENT_NODE,
                node_name=elem_data.get('tagName', 'DIV').upper(),
                node_value='',
                attributes=attributes,
                is_visible=elem_data.get('state', {}).get('isVisible', True),
                children_nodes=[text_node],
            )
            
            # 添加增强的语义化信息（通过metadata存储）
            node.metadata = {
                'type': elem_data.get('type'),  # 组件类型
                'label': elem_data.get('label'),  # Label信息
                'ariaLabel': elem_data.get('ariaLabel'),  # ARIA标签
                'ariaLabelledBy': elem_data.get('ariaLabelledBy'),  # ARIA标签关联
                'ariaDescribedBy': elem_data.get('ariaDescribedBy'),  # ARIA描述关联
                'title': elem_data.get('title'),  # Title属性
                'alt': elem_data.get('alt'),  # Alt属性（图片）
                'placeholder': elem_data.get('placeholder'),  # Placeholder信息
                'textContent': elem_data.get('textContent'),  # 文本内容
                'innerText': elem_data.get('innerText'),  # 内部文本
                'value': elem_data.get('value'),  # 值
                'name': elem_data.get('name'),  # Name属性
                'id': elem_data.get('id'),  # ID属性
                'role': elem_data.get('role'),  # Role属性
                'href': elem_data.get('href'),  # 链接地址
                'options': elem_data.get('options', []),  # 下拉框选项
                'state': elem_data.get('state', {}),  # 状态信息（包含isVisible, isClickable, isEditable, computedStyles, position等）
                'context': elem_data.get('context', {}),  # 上下文信息（包含parentId, parentTag, parentClass, prevSiblingText, nextSiblingText等）
                'formInfo': elem_data.get('formInfo', {}),  # 表单信息
                'linkInfo': elem_data.get('linkInfo', {}),  # 链接信息
                'imageInfo': elem_data.get('imageInfo', {}),  # 图片信息
                'confidence': elem_data.get('confidence', 0.0),  # 置信度
                'source': elem_data.get('source', 'generic'),  # 识别来源
                'xpath': elem_data.get('xpath', ''),  # XPath
            }
            
            # 缓存文本
            node._cached_text = text_content
            
            return node
            
        except Exception as e:
            logger.warning(f"创建DOMNode失败: {e}")
            return None
