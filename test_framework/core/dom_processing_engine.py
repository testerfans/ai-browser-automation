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
        self._last_dom_state: Optional[DOMState] = None  # 保存上一次的DOM状态，用于增量更新
    
    async def process(
        self,
        page: Page,
        strategy: DOMStrategy = DOMStrategy.INTERACTIVE,
        max_elements: int = 1000,
        wait_for_stable: bool = True,
        enable_incremental: bool = True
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
            enable_incremental: 是否启用增量更新（默认True，减少重复DOM提取）
            
        Returns:
            DOMState: DOM状态对象（包含增强的DOM节点）
        """
        if not page:
            return DOMState(selector_map={})
        
        current_url = page.url
        
        try:
            # 等待DOM稳定（如果启用）
            if wait_for_stable:
                await self._wait_for_dom_stable(page)
            
            # 增量更新逻辑：检查页面是否有显著变化
            if enable_incremental and self._last_dom_state:
                # 检查是否在同一页面
                if hasattr(self, '_last_url') and self._last_url == current_url:
                    # 更精确的页面哈希计算，考虑更多页面特征
                    current_title = await page.title()
                    body_selector_count = await page.evaluate("() => document.querySelectorAll('body *').length")
                    body_text_summary = await page.evaluate('''() => {
                        const text = document.body.textContent.trim();
                        return text.substring(0, 200) + text.substring(text.length - 100);
                    }''')
                    
                    # 生成当前页面的更精确哈希
                    import hashlib
                    import time
                    current_hash = hashlib.md5(
                        f"{current_title}{body_selector_count}{body_text_summary}".encode()
                    ).hexdigest()
                    
                    # 获取当前时间戳
                    current_time = time.time()
                    
                    # 检查缓存是否有效（哈希相同且缓存时间小于30秒）
                    last_timestamp = getattr(self._last_dom_state, '_timestamp', 0)
                    if (hasattr(self._last_dom_state, '_page_hash') 
                        and self._last_dom_state._page_hash == current_hash 
                        and current_time - last_timestamp < 30):
                        logger.debug("使用缓存的DOM状态，页面未发生显著变化")
                        return self._last_dom_state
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
            dom_state = self._build_dom_state(processed_elements)
            
            # 保存页面哈希和时间戳到DOM状态，用于增量更新
            if enable_incremental:
                current_title = await page.title()
                body_selector_count = await page.evaluate("() => document.querySelectorAll('body *').length")
                body_text_summary = await page.evaluate('''() => {
                    const text = document.body.textContent.trim();
                    return text.substring(0, 200) + text.substring(text.length - 100);
                }''')
                
                import hashlib
                import time
                
                # 生成更精确的页面哈希
                page_hash = hashlib.md5(
                    f"{current_title}{body_selector_count}{body_text_summary}".encode()
                ).hexdigest()
                
                dom_state._page_hash = page_hash
                dom_state._timestamp = time.time()  # 添加时间戳，用于缓存管理
                
                # 保存当前URL和DOM状态
                self._last_url = current_url
                self._last_dom_state = dom_state
            
            return dom_state
        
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
    
    def match_element(
        self,
        dom_state: DOMState,
        element_name: str,
        action_type: str
    ) -> Optional[DOMNode]:
        """
        根据元素名称和操作类型匹配DOM元素
        
        Args:
            dom_state: DOM状态对象
            element_name: 元素名称
            action_type: 操作类型
            
        Returns:
            DOMNode: 匹配的DOM节点
        """
        if not dom_state or not dom_state.selector_map:
            return None
        
        # 1. 精确匹配：优先使用data-test-id
        test_id_match = self._match_by_data_test_id(dom_state, element_name)
        if test_id_match:
            return test_id_match
        
        # 2. 精确匹配：元素文本或标签
        text_match = self._match_by_text(dom_state, element_name, exact=True)
        if text_match:
            return text_match
        
        # 3. 模糊匹配：元素文本包含
        fuzzy_match = self._match_by_text(dom_state, element_name, exact=False)
        if fuzzy_match:
            return fuzzy_match
        
        # 4. 上下文匹配：根据操作类型匹配
        context_match = self._match_by_context(dom_state, element_name, action_type)
        if context_match:
            return context_match
        
        return None
    
    def _match_by_data_test_id(
        self,
        dom_state: DOMState,
        element_name: str
    ) -> Optional[DOMNode]:
        """
        根据data-test-id匹配元素
        
        Args:
            dom_state: DOM状态对象
            element_name: 元素名称
            
        Returns:
            DOMNode: 匹配的DOM节点
        """
        for node_id, node in dom_state.selector_map.items():
            if node.attributes.get('data-test-id'):
                test_id = node.attributes['data-test-id']
                # 尝试多种匹配模式
                if element_name in test_id or test_id in element_name:
                    return node
        return None
    
    def _match_by_text(
        self,
        dom_state: DOMState,
        element_name: str,
        exact: bool = True
    ) -> Optional[DOMNode]:
        """
        根据文本匹配元素
        
        综合考虑多种匹配因素：
        1. 精确匹配（文本、标签、占位符）
        2. 模糊匹配（基于优化的相似度算法）
        3. 元素属性匹配（id、name、role等）
        4. 元素类型匹配
        5. 可见性和可交互性
        
        Args:
            dom_state: DOM状态对象
            element_name: 元素名称
            exact: 是否精确匹配
            
        Returns:
            DOMNode: 匹配的DOM节点
        """
        best_match = None
        best_score = 0.0
        
        for node_id, node in dom_state.selector_map.items():
            metadata = node.metadata or {}
            state = metadata.get('state', {})
            
            # 跳过不可见元素
            if not state.get('isVisible', True):
                continue
            
            # 收集所有可能的文本匹配项
            text_content = metadata.get('textContent') or metadata.get('text') or ''
            label = metadata.get('label') or ''
            placeholder = metadata.get('placeholder') or ''
            aria_label = metadata.get('ariaLabel') or ''
            title = metadata.get('title') or ''
            alt = metadata.get('alt') or ''
            
            text_candidates = [text_content, label, placeholder, aria_label, title, alt]
            
            # 检查精确匹配
            if exact:
                if element_name in text_candidates:
                    return node
                # 检查id、name、role等属性的精确匹配
                if element_name == node.attributes.get('id'):
                    return node
                if element_name == node.attributes.get('name'):
                    return node
                if element_name == metadata.get('role'):
                    return node
                continue
            
            # 模糊匹配：计算相似度
            for candidate in text_candidates:
                if not candidate:
                    continue
                
                # 计算文本相似度
                similarity = self._calculate_text_similarity(element_name, candidate)
                
                # 如果相似度很低，跳过
                if similarity < 0.5:
                    continue
                
                # 属性加成：检查id、name、role等属性的包含匹配
                attribute_bonus = 0.0
                if element_name in (node.attributes.get('id', '') or ''):
                    attribute_bonus += 0.2
                if element_name in (node.attributes.get('name', '') or ''):
                    attribute_bonus += 0.15
                if element_name in (metadata.get('role', '') or ''):
                    attribute_bonus += 0.1
                
                # 元素类型加成：更匹配的元素类型获得更高分数
                element_type = metadata.get('type', '').lower()
                type_bonus = 0.0
                if element_type:
                    # 简单的类型匹配逻辑
                    if '按钮' in element_type and any(keyword in element_name for keyword in ['按钮', '登录', '提交', '确认', '取消']):
                        type_bonus += 0.15
                    elif '输入' in element_type and any(keyword in element_name for keyword in ['输入', '文本', '用户名', '密码', '邮箱']):
                        type_bonus += 0.15
                    elif '下拉' in element_type and any(keyword in element_name for keyword in ['下拉', '选择', '选项']):
                        type_bonus += 0.15
                    elif '链接' in element_type and any(keyword in element_name for keyword in ['链接', '跳转', '打开']):
                        type_bonus += 0.15
                
                # 可交互性加成：可交互元素获得更高分数
                interactivity_bonus = 0.0
                if state.get('isClickable', False):
                    interactivity_bonus += 0.1
                elif state.get('isEditable', False):
                    interactivity_bonus += 0.08
                
                # 计算总分
                total_score = similarity + attribute_bonus + type_bonus + interactivity_bonus
                
                # 更新最佳匹配
                if total_score > best_score:
                    best_score = total_score
                    best_match = node
        
        # 只有相似度超过阈值才返回结果
        if best_score > 0.7:
            return best_match
        
        return None
    
    def _match_by_context(
        self,
        dom_state: DOMState,
        element_name: str,
        action_type: str
    ) -> Optional[DOMNode]:
        """
        根据上下文匹配元素
        
        考虑多种上下文因素：
        1. 操作类型与元素类型的匹配
        2. 元素的可交互性
        3. 元素的可见性
        4. 元素的文本相似度
        5. 元素的属性匹配
        
        Args:
            dom_state: DOM状态对象
            element_name: 元素名称
            action_type: 操作类型
            
        Returns:
            DOMNode: 匹配的DOM节点
        """
        # 更详细的操作类型与元素类型映射
        element_type_map = {
            "click": ["button", "a", "link", "submit", "btn", "tab", "menuitem"],
            "input": ["input", "textarea", "text", "password", "email", "number"],
            "select": ["select", "dropdown", "combobox"],
            "navigate": ["a", "link", "button"],
            "scroll": ["element", "container", "page"],
            "wait": ["element", "page"],
            "screenshot": ["page", "element"],
            "assert": ["element", "text", "url", "title"],
            "send_keys": ["input", "textarea", "text"],
            "upload": ["input", "file"],
            "go_back": ["browser"],
            "switch": ["tab", "frame", "window"]
        }
        
        allowed_types = element_type_map.get(action_type, [])
        
        best_match = None
        best_score = 0.0
        
        for node_id, node in dom_state.selector_map.items():
            metadata = node.metadata or {}
            state = metadata.get('state', {})
            element_type = metadata.get('type', '').lower()
            
            # 1. 跳过不可见元素
            if not state.get('isVisible', True):
                continue
            
            # 2. 检查元素类型与操作类型的匹配
            type_match = False
            if not allowed_types:
                type_match = True
            else:
                # 检查元素类型是否匹配允许的类型
                for allowed_type in allowed_types:
                    if allowed_type in element_type:
                        type_match = True
                        break
            
            if not type_match:
                continue
            
            # 3. 检查元素的可交互性（根据操作类型）
            interactivity_ok = True
            if action_type in ["click", "input", "select", "send_keys", "upload"]:
                if action_type == "click":
                    if not state.get('isClickable', False):
                        interactivity_ok = False
                elif action_type in ["input", "send_keys", "upload"]:
                    if not state.get('isEditable', False):
                        interactivity_ok = False
            
            if not interactivity_ok:
                continue
            
            # 4. 计算文本相似度
            text_content = metadata.get('textContent') or metadata.get('text') or ''
            label = metadata.get('label') or ''
            placeholder = metadata.get('placeholder') or ''
            aria_label = metadata.get('ariaLabel') or ''
            
            text_candidates = [text_content, label, placeholder, aria_label]
            max_similarity = 0.0
            
            for candidate in text_candidates:
                if not candidate:
                    continue
                similarity = self._calculate_text_similarity(element_name, candidate)
                if similarity > max_similarity:
                    max_similarity = similarity
            
            # 如果相似度太低，跳过
            if max_similarity < 0.4:
                continue
            
            # 5. 属性加成
            attribute_bonus = 0.0
            if element_name in (node.attributes.get('id', '') or ''):
                attribute_bonus += 0.2
            if element_name in (node.attributes.get('name', '') or ''):
                attribute_bonus += 0.15
            if element_name in (metadata.get('role', '') or ''):
                attribute_bonus += 0.1
            
            # 6. 可交互性加成
            interactivity_bonus = 0.0
            if state.get('isClickable', False):
                interactivity_bonus += 0.1
            elif state.get('isEditable', False):
                interactivity_bonus += 0.08
            
            # 7. 计算总分
            total_score = max_similarity + attribute_bonus + interactivity_bonus
            
            # 8. 更新最佳匹配
            if total_score > best_score:
                best_score = total_score
                best_match = node
        
        # 返回最佳匹配
        return best_match
    
    def _calculate_text_similarity(self, text1: str, text2: str) -> float:
        """
        优化的文本相似度计算算法
        
        综合考虑多种因素：
        1. Levenshtein距离（编辑距离）
        2. 共同字符比例
        3. 文本长度比例
        4. 关键词匹配
        
        Args:
            text1: 文本1
            text2: 文本2
            
        Returns:
            float: 相似度分数 (0.0-1.0)
        """
        if not text1 or not text2:
            return 0.0
        
        text1 = text1.strip()
        text2 = text2.strip()
        
        if text1 == text2:
            return 1.0
        
        if len(text1) == 0 or len(text2) == 0:
            return 0.0
        
        # 1. 计算Levenshtein距离（编辑距离）
        def levenshtein_distance(s, t):
            if not s:
                return len(t)
            if not t:
                return len(s)
            
            m, n = len(s), len(t)
            dp = [[0] * (n + 1) for _ in range(m + 1)]
            
            for i in range(m + 1):
                dp[i][0] = i
            for j in range(n + 1):
                dp[0][j] = j
            
            for i in range(1, m + 1):
                for j in range(1, n + 1):
                    cost = 0 if s[i-1] == t[j-1] else 1
                    dp[i][j] = min(
                        dp[i-1][j] + 1,      # 删除
                        dp[i][j-1] + 1,      # 插入
                        dp[i-1][j-1] + cost  # 替换
                    )
            return dp[m][n]
        
        lev_distance = levenshtein_distance(text1, text2)
        # 转换为相似度分数（0.0-1.0）
        lev_similarity = 1.0 - (lev_distance / max(len(text1), len(text2)))
        
        # 2. 共同字符比例
        common_chars = set(text1) & set(text2)
        char_similarity = len(common_chars) / max(len(text1), len(text2))
        
        # 3. 文本长度比例（长度相近的文本相似度更高）
        length_ratio = min(len(text1), len(text2)) / max(len(text1), len(text2))
        
        # 4. 关键词匹配（检查一个文本是否包含另一个）
        contains_score = 0.0
        if text1 in text2 or text2 in text1:
            contains_score = 0.2
        
        # 5. 加权综合相似度
        total_similarity = (
            lev_similarity * 0.5 +
            char_similarity * 0.3 +
            length_ratio * 0.1 +
            contains_score * 0.1
        )
        
        return max(min(total_similarity, 1.0), 0.0)
    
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
                
                # 构建LLM提示词（优化Token消耗）
                prompt = f"""识别组件类型

标签:{element_info['tag']}
类:{classes_str}
属性:{attrs_str}
文本:{element_info['text'][:20] if element_info['text'] else '无'}
Label:{element_info['label'][:20] if element_info['label'] else '无'}
占位:{element_info['placeholder'][:20] if element_info['placeholder'] else '无'}

返回JSON:{{"component_type":"类型","confidence":0.95}}"""
                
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
                        json_match = re.search(r'\{[^{}]*"component_type"[^{}]*\}', content, re.DOTALL)
                    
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
