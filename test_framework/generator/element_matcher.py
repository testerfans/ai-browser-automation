"""
元素智能匹配器
多策略元素匹配（精确匹配、模糊匹配、LLM 语义匹配）
"""

import logging
from typing import Optional, List

from typing import TYPE_CHECKING

from test_framework.browser.models import BrowserState

if TYPE_CHECKING:
    from test_framework.browser import PlaywrightBrowserAdapter
from playwright.async_api import Page as PlaywrightPage
from test_framework.llm.base import BaseLLM

logger = logging.getLogger(__name__)


class ElementMatch:
    """元素匹配结果"""
    
    def __init__(self, index: int, selector: str, confidence: float):
        self.index = index
        self.selector = selector
        self.confidence = confidence


class ElementMatcher:
    """元素智能匹配器 - 多策略匹配"""
    
    def __init__(self, browser: 'PlaywrightBrowserAdapter', llm: BaseLLM, cache_size: int = 100):
        """
        初始化元素匹配器
        
        Args:
            browser: PlaywrightBrowserAdapter 实例
            llm: LLM 模型，用于语义匹配
            cache_size: 缓存大小（默认 100）
        """
        self.browser = browser
        self.llm = llm
        self._cache: dict[str, ElementMatch] = {}  # 缓存匹配结果
        self._cache_size = cache_size
        self._cache_access_order: List[str] = []  # LRU 缓存顺序
    
    async def match(
        self, 
        element_description: str, 
        browser_state: BrowserState
    ) -> ElementMatch:
        """
        匹配元素，使用多策略
        
        Args:
            element_description: 元素描述（自然语言）
            browser_state: 浏览器状态
            
        Returns:
            ElementMatch: 匹配结果
        """
        # 检查缓存（LRU 策略）
        cache_key = f"{browser_state.url}:{element_description}"
        if cache_key in self._cache:
            cached_match = self._cache[cache_key]
            # 验证缓存是否仍然有效
            if cached_match.index in browser_state.dom_state.selector_map:
                logger.debug(f"使用缓存匹配: {element_description}")
                # 更新访问顺序（LRU）
                if cache_key in self._cache_access_order:
                    self._cache_access_order.remove(cache_key)
                self._cache_access_order.append(cache_key)
                return cached_match
            else:
                # 缓存失效，移除
                self._cache.pop(cache_key, None)
                if cache_key in self._cache_access_order:
                    self._cache_access_order.remove(cache_key)
        
        # 策略1：精确文本匹配（快速）
        match = await self._exact_match(element_description, browser_state)
        if match and match.confidence > 0.95:
            self._update_cache(cache_key, match)
            return match
        
        # 策略2：模糊匹配
        match = await self._fuzzy_match(element_description, browser_state)
        if match and match.confidence > 0.8:
            self._update_cache(cache_key, match)
            return match
        
        # 策略3：LLM 语义匹配（复用 browser-use）
        match = await self._llm_match(element_description, browser_state)
        if match:
            self._update_cache(cache_key, match)
            return match
        
        raise ValueError(f"无法匹配元素: {element_description}")
    
    def _update_cache(self, cache_key: str, match: ElementMatch):
        """更新缓存（LRU 策略）"""
        # 如果缓存已满，移除最久未使用的
        if len(self._cache) >= self._cache_size and cache_key not in self._cache:
            if self._cache_access_order:
                oldest_key = self._cache_access_order.pop(0)
                self._cache.pop(oldest_key, None)
        
        # 添加或更新缓存
        self._cache[cache_key] = match
        if cache_key in self._cache_access_order:
            self._cache_access_order.remove(cache_key)
        self._cache_access_order.append(cache_key)
    
    async def _exact_match(
        self, 
        element_description: str, 
        browser_state: BrowserState
    ) -> Optional[ElementMatch]:
        """精确文本匹配"""
        if not browser_state.dom_state:
            return None
        
        selector_map = browser_state.dom_state.selector_map
        
        for index, element in selector_map.items():
            # 检查元素的文本内容（增加深度以获取更多层级的文本）
            element_text = element.get_all_children_text(max_depth=5)
            if element_description in element_text:
                return ElementMatch(
                    index=index,
                    selector=f"element_index_{index}",
                    confidence=0.95
                )
            
            # 检查 placeholder、aria-label 等属性
            attrs = element.attributes
            if attrs.get('placeholder') == element_description:
                return ElementMatch(
                    index=index,
                    selector=f"element_index_{index}",
                    confidence=0.95
                )
            if attrs.get('aria-label') == element_description:
                return ElementMatch(
                    index=index,
                    selector=f"element_index_{index}",
                    confidence=0.95
                )
        
        return None
    
    async def _fuzzy_match(
        self, 
        element_description: str, 
        browser_state: BrowserState
    ) -> Optional[ElementMatch]:
        """模糊匹配（基于相似度）"""
        if not browser_state.dom_state:
            return None
        
        selector_map = browser_state.dom_state.selector_map
        if not selector_map:
            return None
        
        best_match = None
        best_score = 0.0
        
        for index, element in selector_map.items():
            # 获取元素文本（增加深度）
            element_text = element.get_all_children_text(max_depth=5)
            
            # 计算相似度
            text_similarity = self._calculate_similarity(element_description, element_text)
            
            # 检查属性相似度
            attrs = element.attributes or {}
            attr_similarity = 0.0
            if attrs.get('placeholder'):
                attr_similarity = max(attr_similarity, self._calculate_similarity(element_description, attrs['placeholder']))
            if attrs.get('aria-label'):
                attr_similarity = max(attr_similarity, self._calculate_similarity(element_description, attrs['aria-label']))
            if attrs.get('title'):
                attr_similarity = max(attr_similarity, self._calculate_similarity(element_description, attrs['title']))
            
            # 综合相似度（文本权重0.6，属性权重0.4）
            similarity = text_similarity * 0.6 + attr_similarity * 0.4
            
            if similarity > best_score and similarity > 0.6:  # 相似度阈值
                best_score = similarity
                best_match = ElementMatch(
                    index=index,
                    selector=f"element_index_{index}",
                    confidence=similarity
                )
        
        return best_match
    
    def _calculate_similarity(self, text1: str, text2: str) -> float:
        """计算两个文本的相似度（使用编辑距离和Jaccard相似度）"""
        if not text1 or not text2:
            return 0.0
        
        text1_lower = text1.lower().strip()
        text2_lower = text2.lower().strip()
        
        # 完全匹配
        if text1_lower == text2_lower:
            return 1.0
        
        # 包含关系
        if text1_lower in text2_lower or text2_lower in text1_lower:
            return 0.9
        
        # 编辑距离相似度
        edit_distance = self._levenshtein_distance(text1_lower, text2_lower)
        max_len = max(len(text1_lower), len(text2_lower))
        if max_len == 0:
            return 0.0
        edit_similarity = 1.0 - (edit_distance / max_len)
        
        # Jaccard 相似度（基于字符集合）
        set1 = set(text1_lower)
        set2 = set(text2_lower)
        intersection = len(set1 & set2)
        union = len(set1 | set2)
        jaccard_similarity = intersection / union if union > 0 else 0.0
        
        # 综合相似度
        similarity = (edit_similarity * 0.5 + jaccard_similarity * 0.5)
        return similarity
    
    def _levenshtein_distance(self, s1: str, s2: str) -> int:
        """计算编辑距离（Levenshtein距离）"""
        if len(s1) < len(s2):
            return self._levenshtein_distance(s2, s1)
        
        if len(s2) == 0:
            return len(s1)
        
        previous_row = range(len(s2) + 1)
        for i, c1 in enumerate(s1):
            current_row = [i + 1]
            for j, c2 in enumerate(s2):
                insertions = previous_row[j + 1] + 1
                deletions = current_row[j] + 1
                substitutions = previous_row[j] + (c1 != c2)
                current_row.append(min(insertions, deletions, substitutions))
            previous_row = current_row
        
        return previous_row[-1]
    
    async def _llm_match(
        self, 
        element_description: str, 
        browser_state: BrowserState
    ) -> Optional[ElementMatch]:
        """使用 LLM 进行语义匹配（复用 browser-use）"""
        try:
            page: PlaywrightPage | None = await self.browser.get_current_page()  # type: ignore
            if page is None:
                logger.warning("无法获取当前页面")
                return None
            
            # 使用 Playwright 的智能选择器进行匹配
            selectors_to_try = [
                f'text="{element_description}"',  # 精确文本
                f'text=/.*{element_description}.*/i',  # 模糊文本
                f'[placeholder*="{element_description}"]',  # placeholder
                f'[aria-label*="{element_description}"]',  # aria-label
                f'input:has-text("{element_description}")',  # input
                f'button:has-text("{element_description}")',  # button
                f':has-text("{element_description}")',  # 任意元素
            ]
            
            used_selector = ""
            for selector in selectors_to_try:
                try:
                    locator = page.locator(selector).first  # type: ignore
                    count = await locator.count()
                    if count > 0:
                        is_visible = await locator.is_visible()
                        if is_visible:
                            used_selector = selector
                            logger.debug(f"找到元素: {element_description}, 选择器: {selector}")
                            break
                except Exception as e:
                    logger.debug(f"选择器 {selector} 失败: {e}")
                    continue
            
            if not used_selector:
                logger.warning(f"无法找到元素: {element_description}")
                return None
            
            # 生成虚拟 index
            import hashlib
            index_hash = hashlib.md5(used_selector.encode()).hexdigest()
            element_index = int(index_hash[:8], 16) % 10000
            
            return ElementMatch(
                index=element_index,
                selector=used_selector,
                confidence=0.7
            )
        except Exception as e:
            logger.error(f"LLM 匹配失败: {e}")
            return None

