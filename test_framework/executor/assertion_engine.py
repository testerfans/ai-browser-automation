"""
断言引擎
实现多种断言类型的验证
"""

import logging
import re
from typing import Optional, Dict, Any

from test_framework.browser import PlaywrightBrowserAdapter
from test_framework.browser.models import BrowserState
from playwright.async_api import Page as PlaywrightPage

from test_framework.generator.element_matcher import ElementMatcher
from test_framework.models.execution_result import ExecutionStatus

logger = logging.getLogger(__name__)


class AssertionEngine:
    """断言引擎 - 验证测试结果"""
    
    def __init__(self, browser: PlaywrightBrowserAdapter, element_matcher: Optional[ElementMatcher] = None):
        """
        初始化断言引擎
        
        Args:
            browser: PlaywrightBrowserAdapter 实例
            element_matcher: 元素匹配器（可选）
        """
        self.browser = browser
        self.element_matcher = element_matcher
    
    async def assert_element_exists(
        self,
        element_description: str,
        browser_state: Optional[BrowserState] = None
    ) -> tuple[bool, str]:
        """
        断言元素存在
        
        Args:
            element_description: 元素描述（自然语言）
            browser_state: 浏览器状态（可选，如果不提供则获取当前状态）
            
        Returns:
            (是否通过, 错误信息)
        """
        try:
            if browser_state is None:
                browser_state = await self.browser.get_browser_state_summary()
            
            selector_map = browser_state.dom_state.selector_map
            
            # 使用元素匹配器查找元素
            if self.element_matcher:
                try:
                    match = await self.element_matcher.match(element_description, browser_state)
                    if match and match.index in selector_map:
                        return True, ""
                except Exception as e:
                    logger.debug(f"元素匹配器匹配失败: {e}")
            
            # 备用方法：直接搜索文本
            for index, element in selector_map.items():
                element_text = element.get_all_children_text(max_depth=2)
                if element_description.lower() in element_text.lower():
                    return True, ""
                
                attrs = element.attributes or {}
                if (attrs.get('placeholder') and element_description.lower() in attrs['placeholder'].lower()) or \
                   (attrs.get('aria-label') and element_description.lower() in attrs['aria-label'].lower()):
                    return True, ""
            
            return False, f"元素不存在: {element_description}"
            
        except Exception as e:
            return False, f"断言执行失败: {str(e)}"
    
    async def assert_text_contains(
        self,
        element_description: str,
        expected_text: str,
        browser_state: Optional[BrowserState] = None
    ) -> tuple[bool, str]:
        """
        断言文本包含
        
        Args:
            element_description: 元素描述（支持 "页面" 检查整页，"URL" 检查当前URL）
            expected_text: 预期包含的文本（支持正则表达式，用 | 分隔多个可能的值）
            browser_state: 浏览器状态
            
        Returns:
            (是否通过, 错误信息)
        """
        try:
            if browser_state is None:
                browser_state = await self.browser.get_browser_state_summary()
            
            # 特殊处理："页面" 表示检查整个页面内容
            if element_description == "页面":
                # 获取页面文本内容
                page = await self.browser.get_current_page()
                if page is None:
                    return False, "无法获取当前页面"
                
                # 获取页面所有文本
                page_text = await page.evaluate('() => document.body.innerText') or ""
                
                # 规范化文本（移除多余空白）
                page_text_normalized = re.sub(r'\s+', ' ', page_text).strip()
                expected_normalized = re.sub(r'\s+', ' ', expected_text).strip()
                
                # 支持正则表达式（用 | 分隔多个可能的值）
                if '|' in expected_normalized:
                    pattern = expected_normalized  # 已经是正则
                    if re.search(pattern, page_text_normalized, re.IGNORECASE):
                        return True, ""
                    else:
                        # 失败时输出页面内容预览（用于调试）
                        page_preview = page_text_normalized[:500] if len(page_text_normalized) > 500 else page_text_normalized
                        logger.debug(f"断言失败时的页面内容预览: {page_preview}")
                        return False, f"页面不包含任何匹配的文本。期望模式: {expected_text}\n页面内容预览: {page_preview}"
                else:
                    if expected_normalized.lower() in page_text_normalized.lower():
                        return True, ""
                    else:
                        # 失败时输出页面内容预览（用于调试）
                        page_preview = page_text_normalized[:500] if len(page_text_normalized) > 500 else page_text_normalized
                        logger.debug(f"断言失败时的页面内容预览: {page_preview}")
                        return False, f"页面不包含预期文本。预期: {expected_text}\n页面内容预览: {page_preview}"
            
            # 特殊处理："URL" 表示检查当前URL
            if element_description == "URL":
                current_url = browser_state.url
                if expected_text.lower() in current_url.lower():
                    return True, ""
                else:
                    return False, f"URL不包含预期内容。预期: {expected_text}, 实际: {current_url}"
            
            # 普通元素查找
            selector_map = browser_state.dom_state.selector_map
            
            # 查找元素
            found_element = None
            if self.element_matcher:
                try:
                    match = await self.element_matcher.match(element_description, browser_state)
                    if match and match.index in selector_map:
                        found_element = selector_map[match.index]
                except Exception:
                    pass
            
            if not found_element:
                # 备用方法：直接搜索
                for index, element in selector_map.items():
                    element_text = element.get_all_children_text(max_depth=2)
                    if element_description.lower() in element_text.lower():
                        found_element = element
                        break
            
            if not found_element:
                return False, f"元素不存在: {element_description}"
            
            # 获取元素文本
            actual_text = found_element.get_all_children_text(max_depth=2)
            
            if expected_text.lower() in actual_text.lower():
                return True, ""
            else:
                return False, f"文本不包含预期内容。预期: {expected_text}, 实际: {actual_text[:100]}"
            
        except Exception as e:
            return False, f"断言执行失败: {str(e)}"
    
    async def assert_text_equals(
        self,
        element_description: str,
        expected_text: str,
        browser_state: Optional[BrowserState] = None
    ) -> tuple[bool, str]:
        """
        断言文本等于
        
        Args:
            element_description: 元素描述
            expected_text: 预期文本
            browser_state: 浏览器状态
            
        Returns:
            (是否通过, 错误信息)
        """
        try:
            if browser_state is None:
                browser_state = await self.browser.get_browser_state_summary()
            
            selector_map = browser_state.dom_state.selector_map
            
            # 查找元素
            found_element = None
            if self.element_matcher:
                try:
                    match = await self.element_matcher.match(element_description, browser_state)
                    if match and match.index in selector_map:
                        found_element = selector_map[match.index]
                except Exception:
                    pass
            
            if not found_element:
                for index, element in selector_map.items():
                    element_text = element.get_all_children_text(max_depth=2)
                    if element_description.lower() in element_text.lower():
                        found_element = element
                        break
            
            if not found_element:
                return False, f"元素不存在: {element_description}"
            
            # 获取元素文本
            actual_text = found_element.get_all_children_text(max_depth=2).strip()
            
            if actual_text == expected_text:
                return True, ""
            else:
                return False, f"文本不相等。预期: {expected_text}, 实际: {actual_text}"
            
        except Exception as e:
            return False, f"断言执行失败: {str(e)}"
    
    async def assert_number_compare(
        self,
        element_description: str,
        expected_value: str,
        browser_state: Optional[BrowserState] = None
    ) -> tuple[bool, str]:
        """
        断言数值比较
        
        Args:
            element_description: 元素描述
            expected_value: 预期值（支持 >, <, >=, <=, = 等比较符）
            browser_state: 浏览器状态
            
        Returns:
            (是否通过, 错误信息)
        """
        try:
            if browser_state is None:
                browser_state = await self.browser.get_browser_state_summary()
            
            selector_map = browser_state.dom_state.selector_map
            
            # 查找元素
            found_element = None
            if self.element_matcher:
                try:
                    match = await self.element_matcher.match(element_description, browser_state)
                    if match and match.index in selector_map:
                        found_element = selector_map[match.index]
                except Exception:
                    pass
            
            if not found_element:
                for index, element in selector_map.items():
                    element_text = element.get_all_children_text(max_depth=2)
                    if element_description.lower() in element_text.lower():
                        found_element = element
                        break
            
            if not found_element:
                return False, f"元素不存在: {element_description}"
            
            # 获取元素文本并提取数字
            actual_text = found_element.get_all_children_text(max_depth=2)
            numbers = re.findall(r'-?\d+\.?\d*', actual_text)
            if not numbers:
                return False, f"元素文本中未找到数字: {actual_text}"
            
            actual_value = float(numbers[0])
            
            # 解析比较表达式
            # 支持格式：> 100, < 50, >= 10, <= 20, = 15
            comparison_match = re.match(r'([><=]+)\s*([\d.]+)', expected_value.strip())
            if not comparison_match:
                # 尝试直接比较
                try:
                    expected_num = float(expected_value.strip())
                    if actual_value == expected_num:
                        return True, ""
                    else:
                        return False, f"数值不相等。预期: {expected_num}, 实际: {actual_value}"
                except ValueError:
                    return False, f"无法解析预期值: {expected_value}"
            
            operator = comparison_match.group(1)
            expected_num = float(comparison_match.group(2))
            
            # 执行比较
            if operator == '>':
                result = actual_value > expected_num
            elif operator == '<':
                result = actual_value < expected_num
            elif operator == '>=':
                result = actual_value >= expected_num
            elif operator == '<=':
                result = actual_value <= expected_num
            elif operator == '=' or operator == '==':
                result = actual_value == expected_num
            else:
                return False, f"不支持的比较操作符: {operator}"
            
            if result:
                return True, ""
            else:
                return False, f"数值比较失败。预期: {expected_value}, 实际: {actual_value}"
            
        except Exception as e:
            return False, f"断言执行失败: {str(e)}"
    
    async def assert_element_attribute(
        self,
        element_description: str,
        attribute_name: str,
        expected_value: str,
        browser_state: Optional[BrowserState] = None
    ) -> tuple[bool, str]:
        """
        断言元素属性
        
        Args:
            element_description: 元素描述
            attribute_name: 属性名称
            expected_value: 预期属性值
            browser_state: 浏览器状态
            
        Returns:
            (是否通过, 错误信息)
        """
        try:
            if browser_state is None:
                browser_state = await self.browser.get_browser_state_summary()
            
            selector_map = browser_state.dom_state.selector_map
            
            # 查找元素
            found_element = None
            if self.element_matcher:
                try:
                    match = await self.element_matcher.match(element_description, browser_state)
                    if match and match.index in selector_map:
                        found_element = selector_map[match.index]
                except Exception:
                    pass
            
            if not found_element:
                for index, element in selector_map.items():
                    element_text = element.get_all_children_text(max_depth=2)
                    if element_description.lower() in element_text.lower():
                        found_element = element
                        break
            
            if not found_element:
                return False, f"元素不存在: {element_description}"
            
            # 获取属性值
            attrs = found_element.attributes or {}
            actual_value = attrs.get(attribute_name)
            
            if actual_value is None:
                return False, f"元素没有属性: {attribute_name}"
            
            if str(actual_value) == str(expected_value):
                return True, ""
            else:
                return False, f"属性值不匹配。属性: {attribute_name}, 预期: {expected_value}, 实际: {actual_value}"
            
        except Exception as e:
            return False, f"断言执行失败: {str(e)}"
    
    async def assert_to_have_text(
        self,
        element_description: str,
        expected_text: str,
        browser_state: Optional[BrowserState] = None
    ) -> tuple[bool, str]:
        """断言元素包含特定文本（Playwright toHaveText）"""
        return await self.assert_text_equals(element_description, expected_text, browser_state)
    
    async def assert_to_have_value(
        self,
        element_description: str,
        expected_value: str,
        browser_state: Optional[BrowserState] = None
    ) -> tuple[bool, str]:
        """断言输入字段具有特定值（Playwright toHaveValue）"""
        try:
            if browser_state is None:
                browser_state = await self.browser.get_browser_state_summary()
            
            selector_map = browser_state.dom_state.selector_map
            
            # 查找元素
            found_element = None
            if self.element_matcher:
                try:
                    match = await self.element_matcher.match(element_description, browser_state)
                    if match and match.index in selector_map:
                        found_element = selector_map[match.index]
                except Exception:
                    pass
            
            if not found_element:
                for index, element in selector_map.items():
                    element_text = element.get_all_children_text(max_depth=2)
                    if element_description.lower() in element_text.lower():
                        found_element = element
                        break
            
            if not found_element:
                return False, f"元素不存在: {element_description}"
            
            # 获取元素的 value 属性
            attrs = found_element.attributes or {}
            actual_value = attrs.get('value', '')
            
            if str(actual_value) == str(expected_value):
                return True, ""
            else:
                return False, f"值不匹配。预期: {expected_value}, 实际: {actual_value}"
            
        except Exception as e:
            return False, f"断言执行失败: {str(e)}"
    
    async def assert_to_be_checked(
        self,
        element_description: str,
        browser_state: Optional[BrowserState] = None
    ) -> tuple[bool, str]:
        """断言复选框或单选按钮被选中（Playwright toBeChecked）"""
        try:
            if browser_state is None:
                browser_state = await self.browser.get_browser_state_summary()
            
            selector_map = browser_state.dom_state.selector_map
            
            # 查找元素
            found_element = None
            if self.element_matcher:
                try:
                    match = await self.element_matcher.match(element_description, browser_state)
                    if match and match.index in selector_map:
                        found_element = selector_map[match.index]
                except Exception:
                    pass
            
            if not found_element:
                for index, element in selector_map.items():
                    element_text = element.get_all_children_text(max_depth=2)
                    if element_description.lower() in element_text.lower():
                        found_element = element
                        break
            
            if not found_element:
                return False, f"元素不存在: {element_description}"
            
            # 检查是否选中
            attrs = found_element.attributes or {}
            checked = attrs.get('checked', False)
            
            if checked or attrs.get('aria-checked') == 'true':
                return True, ""
            else:
                return False, f"元素未选中: {element_description}"
            
        except Exception as e:
            return False, f"断言执行失败: {str(e)}"
    
    async def assert_to_be_disabled(
        self,
        element_description: str,
        browser_state: Optional[BrowserState] = None
    ) -> tuple[bool, str]:
        """断言元素处于禁用状态（Playwright toBeDisabled）"""
        try:
            if browser_state is None:
                browser_state = await self.browser.get_browser_state_summary()
            
            selector_map = browser_state.dom_state.selector_map
            
            # 查找元素
            found_element = None
            if self.element_matcher:
                try:
                    match = await self.element_matcher.match(element_description, browser_state)
                    if match and match.index in selector_map:
                        found_element = selector_map[match.index]
                except Exception:
                    pass
            
            if not found_element:
                for index, element in selector_map.items():
                    element_text = element.get_all_children_text(max_depth=2)
                    if element_description.lower() in element_text.lower():
                        found_element = element
                        break
            
            if not found_element:
                return False, f"元素不存在: {element_description}"
            
            # 检查是否禁用
            attrs = found_element.attributes or {}
            disabled = attrs.get('disabled') is not None or attrs.get('aria-disabled') == 'true'
            
            if disabled:
                return True, ""
            else:
                return False, f"元素未禁用: {element_description}"
            
        except Exception as e:
            return False, f"断言执行失败: {str(e)}"
    
    async def assert_to_be_editable(
        self,
        element_description: str,
        browser_state: Optional[BrowserState] = None
    ) -> tuple[bool, str]:
        """断言元素是可编辑的（Playwright toBeEditable）"""
        try:
            if browser_state is None:
                browser_state = await self.browser.get_browser_state_summary()
            
            selector_map = browser_state.dom_state.selector_map
            
            # 查找元素
            found_element = None
            if self.element_matcher:
                try:
                    match = await self.element_matcher.match(element_description, browser_state)
                    if match and match.index in selector_map:
                        found_element = selector_map[match.index]
                except Exception:
                    pass
            
            if not found_element:
                for index, element in selector_map.items():
                    element_text = element.get_all_children_text(max_depth=2)
                    if element_description.lower() in element_text.lower():
                        found_element = element
                        break
            
            if not found_element:
                return False, f"元素不存在: {element_description}"
            
            # 检查是否可编辑
            attrs = found_element.attributes or {}
            tag_name = found_element.tag_name.lower()
            
            # 可编辑的元素：input, textarea, contenteditable
            is_editable = (
                tag_name in ['input', 'textarea'] or
                attrs.get('contenteditable') == 'true' or
                (attrs.get('readonly') is None and attrs.get('disabled') is None)
            )
            
            if is_editable:
                return True, ""
            else:
                return False, f"元素不可编辑: {element_description}"
            
        except Exception as e:
            return False, f"断言执行失败: {str(e)}"
    
    async def assert_to_be_visible(
        self,
        element_description: str,
        browser_state: Optional[BrowserState] = None
    ) -> tuple[bool, str]:
        """断言元素是可见的（Playwright toBeVisible）"""
        try:
            if browser_state is None:
                browser_state = await self.browser.get_browser_state_summary()
            
            selector_map = browser_state.dom_state.selector_map
            
            # 查找元素
            found_element = None
            if self.element_matcher:
                try:
                    match = await self.element_matcher.match(element_description, browser_state)
                    if match and match.index in selector_map:
                        found_element = selector_map[match.index]
                except Exception:
                    pass
            
            if not found_element:
                for index, element in selector_map.items():
                    element_text = element.get_all_children_text(max_depth=2)
                    if element_description.lower() in element_text.lower():
                        found_element = element
                        break
            
            if not found_element:
                return False, f"元素不存在: {element_description}"
            
            # 检查是否可见（在 selector_map 中的元素通常是可见的）
            # 进一步检查样式属性
            attrs = found_element.attributes or {}
            style = attrs.get('style', '')
            
            # 检查是否隐藏
            if 'display: none' in style or 'visibility: hidden' in style:
                return False, f"元素不可见（被隐藏）: {element_description}"
            
            return True, ""
            
        except Exception as e:
            return False, f"断言执行失败: {str(e)}"
    
    async def assert_to_be_hidden(
        self,
        element_description: str,
        browser_state: Optional[BrowserState] = None
    ) -> tuple[bool, str]:
        """断言元素是隐藏的（Playwright toBeHidden）"""
        try:
            if browser_state is None:
                browser_state = await self.browser.get_browser_state_summary()
            
            selector_map = browser_state.dom_state.selector_map
            
            # 查找元素（可能在 DOM 中但不可见）
            found_element = None
            if self.element_matcher:
                try:
                    match = await self.element_matcher.match(element_description, browser_state)
                    if match and match.index in selector_map:
                        found_element = selector_map[match.index]
                except Exception:
                    pass
            
            if not found_element:
                # 元素可能不在 selector_map 中（因为不可见）
                # 尝试通过 evaluate 查找
                try:
                    page: Optional[PlaywrightPage] = await self.browser.get_current_page()
                    if page:
                        # 使用 JavaScript 查找元素
                        js_code = f"""
                        (function() {{
                            const elements = document.querySelectorAll('*');
                            for (let el of elements) {{
                                const text = el.textContent || el.innerText || '';
                                if (text.includes('{element_description}')) {{
                                    const style = window.getComputedStyle(el);
                                    if (style.display === 'none' || style.visibility === 'hidden' || style.opacity === '0') {{
                                        return true;
                                    }}
                                }}
                            }}
                            return false;
                        }})()
                        """
                        result = await page.evaluate(js_code)
                        if result:
                            return True, ""
                except Exception:
                    pass
                
                return False, f"元素不存在或未隐藏: {element_description}"
            
            # 检查是否隐藏
            attrs = found_element.attributes or {}
            style = attrs.get('style', '')
            
            if 'display: none' in style or 'visibility: hidden' in style:
                return True, ""
            else:
                return False, f"元素未隐藏: {element_description}"
            
        except Exception as e:
            return False, f"断言执行失败: {str(e)}"
    
    async def assert_to_have_class(
        self,
        element_description: str,
        expected_class: str,
        browser_state: Optional[BrowserState] = None
    ) -> tuple[bool, str]:
        """断言元素具有特定的 CSS 类（Playwright toHaveClass）"""
        try:
            if browser_state is None:
                browser_state = await self.browser.get_browser_state_summary()
            
            selector_map = browser_state.dom_state.selector_map
            
            # 查找元素
            found_element = None
            if self.element_matcher:
                try:
                    match = await self.element_matcher.match(element_description, browser_state)
                    if match and match.index in selector_map:
                        found_element = selector_map[match.index]
                except Exception:
                    pass
            
            if not found_element:
                for index, element in selector_map.items():
                    element_text = element.get_all_children_text(max_depth=2)
                    if element_description.lower() in element_text.lower():
                        found_element = element
                        break
            
            if not found_element:
                return False, f"元素不存在: {element_description}"
            
            # 获取元素的 class 属性
            attrs = found_element.attributes or {}
            element_classes = attrs.get('class', '').split()
            
            if expected_class in element_classes:
                return True, ""
            else:
                return False, f"元素不包含 CSS 类 '{expected_class}'。实际类: {element_classes}"
            
        except Exception as e:
            return False, f"断言执行失败: {str(e)}"
    
    async def assert_to_have_count(
        self,
        element_description: str,
        expected_count: int,
        browser_state: Optional[BrowserState] = None
    ) -> tuple[bool, str]:
        """断言匹配的元素数量（Playwright toHaveCount）"""
        try:
            if browser_state is None:
                browser_state = await self.browser.get_browser_state_summary()
            
            selector_map = browser_state.dom_state.selector_map
            
            # 计算匹配的元素数量
            count = 0
            for index, element in selector_map.items():
                element_text = element.get_all_children_text(max_depth=2)
                if element_description.lower() in element_text.lower():
                    count += 1
            
            if count == expected_count:
                return True, ""
            else:
                return False, f"元素数量不匹配。预期: {expected_count}, 实际: {count}"
            
        except Exception as e:
            return False, f"断言执行失败: {str(e)}"
    
    async def assert_to_have_css(
        self,
        element_description: str,
        css_property: str,
        expected_value: str,
        browser_state: Optional[BrowserState] = None
    ) -> tuple[bool, str]:
        """断言元素的 CSS 属性具有特定值（Playwright toHaveCSS）"""
        try:
            if browser_state is None:
                browser_state = await self.browser.get_browser_state_summary()
            
            selector_map = browser_state.dom_state.selector_map
            
            # 查找元素
            found_element = None
            if self.element_matcher:
                try:
                    match = await self.element_matcher.match(element_description, browser_state)
                    if match and match.index in selector_map:
                        found_element = selector_map[match.index]
                except Exception:
                    pass
            
            if not found_element:
                for index, element in selector_map.items():
                    element_text = element.get_all_children_text(max_depth=2)
                    if element_description.lower() in element_text.lower():
                        found_element = element
                        break
            
            if not found_element:
                return False, f"元素不存在: {element_description}"
            
            # 使用 JavaScript 获取计算后的 CSS 值
            # 简化实现：通过元素的 style 属性获取内联样式
            attrs = found_element.attributes or {}
            style = attrs.get('style', '')
            
            # 检查内联样式
            if css_property in style:
                # 简单的样式匹配（实际应该解析 CSS）
                if expected_value in style:
                    return True, ""
                else:
                    return False, f"CSS 属性 '{css_property}' 的值不匹配。预期: {expected_value}, 实际样式: {style}"
            
            # 对于计算后的样式，需要更复杂的实现（使用 CDP 或 JavaScript）
            # 暂时返回提示信息
            return False, f"CSS 断言需要更复杂的实现（需要获取计算后的样式）。当前仅支持内联样式检查。属性: {css_property}, 预期值: {expected_value}"
            
        except Exception as e:
            return False, f"断言执行失败: {str(e)}"
    
    async def assert_to_have_id(
        self,
        element_description: str,
        expected_id: str,
        browser_state: Optional[BrowserState] = None
    ) -> tuple[bool, str]:
        """断言元素具有特定的 ID（Playwright toHaveId）"""
        try:
            if browser_state is None:
                browser_state = await self.browser.get_browser_state_summary()
            
            selector_map = browser_state.dom_state.selector_map
            
            # 查找元素
            found_element = None
            if self.element_matcher:
                try:
                    match = await self.element_matcher.match(element_description, browser_state)
                    if match and match.index in selector_map:
                        found_element = selector_map[match.index]
                except Exception:
                    pass
            
            if not found_element:
                for index, element in selector_map.items():
                    element_text = element.get_all_children_text(max_depth=2)
                    if element_description.lower() in element_text.lower():
                        found_element = element
                        break
            
            if not found_element:
                return False, f"元素不存在: {element_description}"
            
            # 获取元素的 id 属性
            attrs = found_element.attributes or {}
            actual_id = attrs.get('id', '')
            
            if actual_id == expected_id:
                return True, ""
            else:
                return False, f"ID 不匹配。预期: {expected_id}, 实际: {actual_id}"
            
        except Exception as e:
            return False, f"断言执行失败: {str(e)}"
    
    async def assert_to_have_title(
        self,
        expected_title: str,
        browser_state: Optional[BrowserState] = None
    ) -> tuple[bool, str]:
        """断言页面标题（Playwright toHaveTitle）"""
        try:
            if browser_state is None:
                browser_state = await self.browser.get_browser_state_summary()
            
            # 从浏览器状态获取标题
            actual_title = browser_state.title or ""
            
            if expected_title.lower() in actual_title.lower() or actual_title == expected_title:
                return True, ""
            else:
                return False, f"页面标题不匹配。预期: {expected_title}, 实际: {actual_title}"
            
        except Exception as e:
            return False, f"断言执行失败: {str(e)}"
    
    async def assert_to_have_url(
        self,
        expected_url: str,
        browser_state: Optional[BrowserState] = None
    ) -> tuple[bool, str]:
        """断言页面 URL（Playwright toHaveURL）"""
        try:
            if browser_state is None:
                browser_state = await self.browser.get_browser_state_summary()
            
            actual_url = browser_state.url or ""
            
            # 支持部分匹配（包含）或完全匹配
            if expected_url in actual_url or actual_url == expected_url:
                return True, ""
            else:
                return False, f"页面 URL 不匹配。预期: {expected_url}, 实际: {actual_url}"
            
        except Exception as e:
            return False, f"断言执行失败: {str(e)}"
    
    async def execute_assertion(
        self,
        assertion: Any,  # 可以是 Assertion 对象或 Dict
        browser_state: Optional[BrowserState] = None
    ) -> tuple[bool, str]:
        """
        执行断言（根据断言类型自动选择方法）
        
        支持 Playwright 常用断言：
        - toHaveText, toHaveValue, toBeChecked, toBeDisabled, toBeEditable
        - toBeVisible, toBeHidden, toHaveAttribute, toHaveClass
        - toHaveCount, toHaveCSS, toHaveId, toHaveTitle, toHaveURL
        
        Args:
            assertion: 断言对象（Assertion）或断言字典，包含 type, element, expected 等字段
            browser_state: 浏览器状态
            
        Returns:
            (是否通过, 错误信息)
        """
        # 兼容 Assertion 对象和字典
        if hasattr(assertion, 'type'):  # Assertion 对象
            assert_type = assertion.type.value.lower() if hasattr(assertion.type, 'value') else str(assertion.type).lower()
            element_description = assertion.element or ''
            expected = assertion.expected or ''
            attribute_name = assertion.attribute or ''
            css_property = assertion.attribute or ''  # CSS 属性也可以用 attribute 字段
        else:  # 字典（向后兼容）
            assert_type = assertion.get('type', '').lower()
            element_description = assertion.get('element', '')
            expected = assertion.get('expected', '')
            attribute_name = assertion.get('attribute_name', '')
            css_property = assertion.get('css_property', '')
        
        # Playwright 断言
        if assert_type == 'tohavetext' or assert_type == 'have_text':
            return await self.assert_to_have_text(element_description, expected, browser_state)
        elif assert_type == 'tohavevalue' or assert_type == 'have_value':
            return await self.assert_to_have_value(element_description, expected, browser_state)
        elif assert_type == 'tobechecked' or assert_type == 'be_checked':
            return await self.assert_to_be_checked(element_description, browser_state)
        elif assert_type == 'tobedisabled' or assert_type == 'be_disabled':
            return await self.assert_to_be_disabled(element_description, browser_state)
        elif assert_type == 'tobeeditable' or assert_type == 'be_editable':
            return await self.assert_to_be_editable(element_description, browser_state)
        elif assert_type == 'tobevisible' or assert_type == 'be_visible':
            return await self.assert_to_be_visible(element_description, browser_state)
        elif assert_type == 'tobehidden' or assert_type == 'be_hidden':
            return await self.assert_to_be_hidden(element_description, browser_state)
        elif assert_type == 'tohaveclass' or assert_type == 'have_class':
            return await self.assert_to_have_class(element_description, expected, browser_state)
        elif assert_type == 'tohavecount' or assert_type == 'have_count':
            try:
                expected_count = int(expected)
            except ValueError:
                return False, f"无效的预期数量: {expected}"
            return await self.assert_to_have_count(element_description, expected_count, browser_state)
        elif assert_type == 'tohavecss' or assert_type == 'have_css':
            if not css_property and isinstance(assertion, dict):
                css_property = assertion.get('css_property', '')
            return await self.assert_to_have_css(element_description, css_property, expected, browser_state)
        elif assert_type == 'tohaveid' or assert_type == 'have_id':
            return await self.assert_to_have_id(element_description, expected, browser_state)
        elif assert_type == 'tohavetitle' or assert_type == 'have_title':
            return await self.assert_to_have_title(expected, browser_state)
        elif assert_type == 'tohaveurl' or assert_type == 'have_url':
            return await self.assert_to_have_url(expected, browser_state)
        
        # 原有断言（向后兼容）
        elif assert_type == 'exists' or assert_type == 'element_exists':
            return await self.assert_element_exists(element_description, browser_state)
        elif assert_type == 'contains' or assert_type == 'text_contains':
            return await self.assert_text_contains(element_description, expected, browser_state)
        elif assert_type == 'text_not_contains':
            # 新增：文本不包含断言（用于 URL检查和负面文本断言）
            result, msg = await self.assert_text_contains(element_description, expected, browser_state)
            # 反转结果
            if result:
                return False, f"页面包含不应出现的文本: {expected}"
            else:
                return True, ""
        elif assert_type == 'equals' or assert_type == 'text_equals':
            return await self.assert_text_equals(element_description, expected, browser_state)
        elif assert_type == 'number' or assert_type == 'number_compare':
            return await self.assert_number_compare(element_description, expected, browser_state)
        elif assert_type == 'attribute' or assert_type == 'element_attribute':
            if not attribute_name and isinstance(assertion, dict):
                attribute_name = assertion.get('attribute_name', '')
            return await self.assert_element_attribute(element_description, attribute_name, expected, browser_state)
        else:
            # 默认尝试文本包含
            if expected:
                return await self.assert_text_contains(element_description, expected, browser_state)
            else:
                return await self.assert_element_exists(element_description, browser_state)

