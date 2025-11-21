"""
断言引擎（v3.0架构）

验证Action的预期结果，或执行显式断言
"""

import logging
import re
from typing import Optional, Dict, Any
from playwright.async_api import Page

from test_framework.models.action import Action, ActionType
from test_framework.dom.models import DOMState

logger = logging.getLogger(__name__)


class AssertionEngine:
    """
    断言引擎
    
    职责：验证Action的预期结果，或执行显式断言
    输入：Action对象（断言类型）+ 页面状态
    """
    
    def __init__(self):
        pass
    
    async def verify(
        self,
        action: Action,
        page: Page,
        dom_state: Optional[DOMState] = None
    ) -> bool:
        """
        验证断言
        
        Args:
            action: Action对象（断言类型）
            page: Playwright Page对象
            dom_state: 当前DOM状态（可选）
            
        Returns:
            bool: 断言是否通过
        """
        try:
            # 解析断言类型和预期值
            assertion_type, expected_value = self._parse_assertion(action)
            
            if assertion_type == "text_contains":
                return await self._verify_text_contains(page, expected_value)
            elif assertion_type == "url_contains":
                return await self._verify_url_contains(page, expected_value)
            elif assertion_type == "title_contains":
                return await self._verify_title_contains(page, expected_value)
            elif assertion_type == "element_exists":
                return await self._verify_element_exists(page, expected_value, dom_state)
            else:
                logger.warning(f"未支持的断言类型: {assertion_type}")
                return False
                
        except Exception as e:
            logger.error(f"断言验证失败: {e}", exc_info=True)
            return False
    
    def _parse_assertion(self, action: Action) -> tuple[str, Optional[str]]:
        """
        解析断言类型和预期值
        
        Returns:
            (assertion_type, expected_value)
        """
        description = action.description or ""
        expected_value = action.expected_value or action.value
        
        # 优先使用action中的断言信息
        if action.assertion_type:
            return action.assertion_type, expected_value
        
        # 从描述中解析
        # 优先匹配"页面存在"和"页面包含"（在检查其他关键词之前）
        if "页面存在" in description:
            # 提取"页面存在"后面的文本（支持中英文引号）
            # 先尝试匹配带引号的情况（中文引号 " "）
            match = re.search(r'页面存在[""]([^""]+)[""]', description)
            if not match:
                # 尝试匹配英文引号
                match = re.search(r'页面存在["\']([^"\']+)["\']', description)
            if match:
                text = match.group(1).strip()
                # 去除可能的引号（中英文引号：""''"）
                text = text.strip('"\'"\u201c\u201d\u2018\u2019')
                return "text_contains", text
            # 如果没有引号，提取"页面存在"后面的所有内容
            match = re.search(r'页面存在(.+)', description)
            if match:
                text = match.group(1).strip()
                # 去除可能的引号（中英文引号：""''"）
                text = text.strip('"\'"\u201c\u201d\u2018\u2019')
                return "text_contains", text
        
        if "页面包含" in description:
            # 提取"页面包含"后面的文本（支持中英文引号）
            match = re.search(r'页面包含[""]([^""]+)[""]', description)
            if not match:
                # 尝试匹配英文引号
                match = re.search(r'页面包含["\']([^"\']+)["\']', description)
            if match:
                text = match.group(1).strip()
                # 去除可能的引号（中英文引号：""''"）
                text = text.strip('"\'"\u201c\u201d\u2018\u2019')
                return "text_contains", text
            match = re.search(r'页面包含(.+)', description)
            if match:
                text = match.group(1).strip()
                # 去除可能的引号（中英文引号：""''"）
                text = text.strip('"\'"\u201c\u201d\u2018\u2019')
                return "text_contains", text
        
        description_lower = description.lower()
        
        # URL包含
        if "url包含" in description_lower or "url contains" in description_lower:
            return "url_contains", expected_value
        
        # 标题包含
        if "标题包含" in description_lower or "title contains" in description_lower:
            return "title_contains", expected_value
        
        # 元素存在
        if "元素存在" in description or "element exists" in description_lower:
            return "element_exists", expected_value
        
        # 默认：文本包含
        return "text_contains", expected_value or description
    
    async def _verify_text_contains(self, page: Page, expected_text: Optional[str]) -> bool:
        """验证页面包含文本"""
        if not expected_text:
            return False
        
        try:
            # 去除引号（如果存在，包括中英文引号：""''"）
            expected_text = expected_text.strip('"\'"\u201c\u201d\u2018\u2019')
            
            # 获取页面文本内容
            body_text = await page.evaluate("() => document.body.innerText || document.body.textContent || ''")
            
            if expected_text in body_text:
                logger.info(f"✅ 断言通过: 页面包含文本 '{expected_text}'")
                return True
            else:
                logger.error(f"❌ 断言失败: 页面不包含文本 '{expected_text}'")
                logger.debug(f"页面内容预览: {body_text[:200]}")
                return False
        except Exception as e:
            logger.error(f"验证文本包含失败: {e}")
            return False
    
    async def _verify_url_contains(self, page: Page, expected_url: Optional[str]) -> bool:
        """验证URL包含"""
        if not expected_url:
            return False
        
        try:
            current_url = page.url
            if expected_url in current_url:
                logger.info(f"✅ 断言通过: URL包含 '{expected_url}'")
                return True
            else:
                logger.error(f"❌ 断言失败: URL不包含 '{expected_url}'，当前URL: {current_url}")
                return False
        except Exception as e:
            logger.error(f"验证URL包含失败: {e}")
            return False
    
    async def _verify_title_contains(self, page: Page, expected_title: Optional[str]) -> bool:
        """验证标题包含"""
        if not expected_title:
            return False
        
        try:
            current_title = await page.title()
            if expected_title in current_title:
                logger.info(f"✅ 断言通过: 标题包含 '{expected_title}'")
                return True
            else:
                logger.error(f"❌ 断言失败: 标题不包含 '{expected_title}'，当前标题: {current_title}")
                return False
        except Exception as e:
            logger.error(f"验证标题包含失败: {e}")
            return False
    
    async def _verify_element_exists(
        self,
        page: Page,
        element_desc: Optional[str],
        dom_state: Optional[DOMState]
    ) -> bool:
        """验证元素存在"""
        if not element_desc:
            return False
        
        try:
            # 尝试在DOM状态中查找
            if dom_state:
                for node_id, node in dom_state.selector_map.items():
                    node_text = node.get_all_children_text(max_depth=3)
                    if element_desc in node_text:
                        logger.info(f"✅ 断言通过: 元素存在 '{element_desc}'")
                        return True
            
            # 降级：尝试使用文本定位器
            try:
                locator = page.locator(f"text={element_desc}").first
                if await locator.count() > 0:
                    logger.info(f"✅ 断言通过: 元素存在 '{element_desc}'")
                    return True
            except:
                pass
            
            logger.error(f"❌ 断言失败: 元素不存在 '{element_desc}'")
            return False
        except Exception as e:
            logger.error(f"验证元素存在失败: {e}")
            return False
