"""
浏览器操作工具
提供浏览器操作的统一接口，直接使用 Playwright 实现
"""

import logging
from typing import Optional

from playwright.async_api import Page as PlaywrightPage

from test_framework.browser import PlaywrightBrowserAdapter

logger = logging.getLogger(__name__)


class BrowserActions:
    """浏览器操作工具"""
    
    def __init__(self, browser: PlaywrightBrowserAdapter):
        """
        初始化浏览器操作工具
        
        Args:
            browser: PlaywrightBrowserAdapter 实例
        """
        self.browser = browser
    
    async def navigate(self, url: str, new_tab: bool = False):
        """
        导航到 URL
        
        Args:
            url: 目标 URL
            new_tab: 是否在新标签页打开
        """
        if new_tab:
            # 在新标签页打开
            page = await self.browser.get_current_page()
            if page:
                context = page.context
                await context.new_page()
                new_page = context.pages[-1]
                await new_page.goto(url, wait_until="networkidle", timeout=30000)
                logger.info(f"🔗 已在新标签页打开: {url}")
        else:
            # 在当前页面导航
            await self.browser.navigate_to(url)
            logger.info(f"🔗 已导航到: {url}")
    
    async def click(self, index: int, coordinate_x: Optional[float] = None, coordinate_y: Optional[float] = None):
        """
        点击元素
        
        Args:
            index: 元素索引
            coordinate_x: X 坐标（可选）
            coordinate_y: Y 坐标（可选）
        """
        page = await self.browser.get_current_page()
        if not page:
            raise RuntimeError("无法获取当前页面")
        
        # 优先使用坐标点击
        if coordinate_x is not None and coordinate_y is not None:
            await page.mouse.click(coordinate_x, coordinate_y)
            logger.info(f"✅ 已点击坐标: ({coordinate_x}, {coordinate_y})")
            return
        
        # 通过索引点击
        browser_state = await self.browser.get_browser_state_summary()
        if index not in browser_state.dom_state.selector_map:
            raise ValueError(f"元素索引 {index} 不存在")
        
        element = browser_state.dom_state.selector_map[index]
        selector = element.attributes.get('selector') or f'[data-index="{index}"]'
        
        # 尝试使用选择器点击
        try:
            locator = page.locator(selector).first
            await locator.click()
            logger.info(f"✅ 已点击元素索引: {index}")
        except Exception as e:
            # 如果选择器失败，使用 JavaScript 点击
            logger.debug(f"选择器点击失败: {e}, 使用 JavaScript")
            await page.evaluate(f"""
                (index) => {{
                    const elements = document.querySelectorAll('*');
                    let currentIndex = 0;
                    for (let el of elements) {{
                        if (el.offsetParent !== null) {{ // 可见元素
                            if (currentIndex === index) {{
                                el.click();
                                return true;
                            }}
                            currentIndex++;
                        }}
                    }}
                    return false;
                }}
            """, index)
            logger.info(f"✅ 已通过 JavaScript 点击元素索引: {index}")
    
    async def input(self, index: int, text: str):
        """
        输入文本
        
        Args:
            index: 元素索引
            text: 要输入的文本
        """
        page = await self.browser.get_current_page()
        if not page:
            raise RuntimeError("无法获取当前页面")
        
        browser_state = await self.browser.get_browser_state_summary()
        if index not in browser_state.dom_state.selector_map:
            raise ValueError(f"元素索引 {index} 不存在")
        
        element = browser_state.dom_state.selector_map[index]
        selector = element.attributes.get('selector') or f'[data-index="{index}"]'
        
        try:
            locator = page.locator(selector).first
            await locator.fill(text)
            logger.info(f"✅ 已输入文本到元素索引: {index}")
        except Exception as e:
            logger.debug(f"选择器输入失败: {e}, 使用 JavaScript")
            await page.evaluate("""
                ([index, text]) => {
                    const elements = document.querySelectorAll('input, textarea');
                    let currentIndex = 0;
                    for (let el of elements) {
                        if (el.offsetParent !== null) {
                            if (currentIndex === index) {
                                el.value = text;
                                el.dispatchEvent(new Event('input', { bubbles: true }));
                                el.dispatchEvent(new Event('change', { bubbles: true }));
                                return true;
                            }
                            currentIndex++;
                        }
                    }
                    return false;
                }
            """, [index, text])
            logger.info(f"✅ 已通过 JavaScript 输入文本到元素索引: {index}")
    
    async def select_dropdown(self, index: int, text: str):
        """
        选择下拉选项
        
        Args:
            index: 下拉框元素索引
            text: 要选择的选项文本
        """
        page = await self.browser.get_current_page()
        if not page:
            raise RuntimeError("无法获取当前页面")
        
        browser_state = await self.browser.get_browser_state_summary()
        if index not in browser_state.dom_state.selector_map:
            raise ValueError(f"元素索引 {index} 不存在")
        
        element = browser_state.dom_state.selector_map[index]
        
        # 使用 Playwright 选择下拉选项（兼容原生 select 和自定义下拉框）
        # 先找到元素并点击展开
        element = browser_state.dom_state.selector_map[index]
        selector = element.attributes.get('selector') or f'[data-index="{index}"]'
        
        try:
            # 尝试使用选择器定位
            locator = page.locator(selector).first
            await locator.click()
            await page.wait_for_timeout(500)  # 等待下拉菜单展开
            
            # 处理原生 select
            if element.tag_name.lower() == 'select':
                # 使用 Playwright 的 select_option
                await locator.select_option(label=text)
                logger.info(f"✅ 已选择下拉选项: {text} (元素索引: {index})")
                return
            
            # 处理自定义下拉框（Element UI 等）
            # 等待下拉菜单出现
            dropdown_selectors = [
                '.el-select-dropdown',
                '.ant-select-dropdown',
                '[role="listbox"]'
            ]
            
            dropdown_locator = None
            for dropdown_selector in dropdown_selectors:
                try:
                    dropdown_locator = page.locator(dropdown_selector).first
                    if await dropdown_locator.count() > 0:
                        break
                except Exception:
                    continue
            
            if dropdown_locator is None or await dropdown_locator.count() == 0:
                raise ValueError("下拉菜单未找到")
            
            # 查找并点击选项
            option_selectors = [
                f'.el-select-dropdown__item:has-text("{text}")',
                f'.ant-select-item:has-text("{text}")',
                f'[role="option"]:has-text("{text}")',
            ]
            
            option_clicked = False
            for option_selector in option_selectors:
                try:
                    option_locator = page.locator(option_selector).first
                    if await option_locator.count() > 0:
                        await option_locator.click()
                        option_clicked = True
                        break
                except Exception:
                    continue
            
            if not option_clicked:
                raise ValueError(f"未找到选项: {text}")
            
            logger.info(f"✅ 已选择下拉选项: {text} (元素索引: {index})")
            
        except Exception as e:
            logger.debug(f"选择器方法失败: {e}, 使用 JavaScript 方法")
            # 降级到 JavaScript 方法
            result = await page.evaluate("""
                ([index, targetText]) => {
                const elements = document.querySelectorAll('*');
                let currentIndex = 0;
                let targetElement = null;
                
                // 找到目标元素
                    for (let el of elements) {
                        if (el.offsetParent !== null) {
                            if (currentIndex === index) {
                            targetElement = el;
                            break;
                            }
                        currentIndex++;
                        }
                    }
                
                    if (!targetElement) return { success: false, error: 'Element not found' };
                
                // 处理原生 select
                    if (targetElement.tagName.toLowerCase() === 'select') {
                    const options = Array.from(targetElement.options);
                    const targetTextLower = targetText.toLowerCase();
                    
                        for (const option of options) {
                            if (option.text.trim().toLowerCase() === targetTextLower) {
                            targetElement.value = option.value;
                                targetElement.dispatchEvent(new Event('change', { bubbles: true }));
                                return { success: true, message: `Selected option: ${option.text.trim()}` };
                            }
                        }
                        return { success: false, error: `Option '${targetText}' not found` };
                    }
                
                    // 处理自定义下拉框
                targetElement.click();
                    return { success: true, message: 'Clicked dropdown' };
                }
            """, [index, text])
            
            if not result.get('success'):
                error_msg = result.get('error', 'Unknown error')
                raise ValueError(f"选择下拉选项失败: {error_msg}")
            
            # 等待下拉菜单出现并选择
            await page.wait_for_timeout(500)
            option_result = await page.evaluate("""
                (targetText) => {
                        const dropdown = document.querySelector('.el-select-dropdown, .ant-select-dropdown, [role="listbox"]');
                    if (!dropdown) return { success: false, error: 'Dropdown menu not found' };
                        
                        const options = dropdown.querySelectorAll('.el-select-dropdown__item, .ant-select-item, [role="option"]');
                        const targetTextLower = targetText.toLowerCase();
                        
                    for (const option of options) {
                            const optionText = option.textContent || option.innerText || '';
                        if (optionText.trim().toLowerCase() === targetTextLower) {
                                option.click();
                            return { success: true, message: `Selected option: ${optionText.trim()}` };
                        }
                    }
                    
                    return { success: false, error: `Option '${targetText}' not found` };
                }
            """, text)
        
            if option_result.get('success'):
                logger.info(f"✅ 已选择下拉选项: {text} (元素索引: {index})")
            else:
                error_msg = option_result.get('error', 'Unknown error')
                raise ValueError(f"选择下拉选项失败: {error_msg}")
    
    async def go_back(self):
        """返回上一页"""
        page = await self.browser.get_current_page()
        if page:
            await page.go_back()
            logger.info("✅ 已返回上一页")
    
    async def scroll(self, down: bool = True, pages: float = 1.0, index: Optional[int] = None):
        """
        滚动页面
        
        Args:
            down: 是否向下滚动
            pages: 滚动页数
            index: 元素索引（可选，如果指定则滚动到该元素）
        """
        page = await self.browser.get_current_page()
        if not page:
            raise RuntimeError("无法获取当前页面")
        
        if index is not None:
            # 滚动到指定元素
            browser_state = await self.browser.get_browser_state_summary()
            if index in browser_state.dom_state.selector_map:
                element = browser_state.dom_state.selector_map[index]
                selector = element.attributes.get('selector') or f'[data-index="{index}"]'
                locator = page.locator(selector).first
                await locator.scroll_into_view_if_needed()
                logger.info(f"✅ 已滚动到元素索引: {index}")
        else:
            # 滚动页面
            scroll_amount = int(pages * 500)  # 每页约 500px
            if down:
                await page.evaluate(f"window.scrollBy(0, {scroll_amount})")
            else:
                await page.evaluate(f"window.scrollBy(0, -{scroll_amount})")
            logger.info(f"✅ 已{'向下' if down else '向上'}滚动 {pages} 页")
    
    async def search(self, query: str, engine: str = "duckduckgo"):
        """
        搜索
        
        Args:
            query: 搜索查询
            engine: 搜索引擎（duckduckgo, google, bing）
        """
        search_urls = {
            "duckduckgo": f"https://duckduckgo.com/?q={query}",
            "google": f"https://www.google.com/search?q={query}",
            "bing": f"https://www.bing.com/search?q={query}",
        }
        
        url = search_urls.get(engine.lower(), search_urls["duckduckgo"])
        await self.navigate(url)
        logger.info(f"✅ 已搜索: {query} (引擎: {engine})")

