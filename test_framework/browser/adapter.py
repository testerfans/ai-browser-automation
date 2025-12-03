"""
Playwright 浏览器适配器
用于桥接 Playwright 和 browser-use 接口
"""

import asyncio
import logging
from typing import Optional, Dict, Any
from pathlib import Path

from playwright.async_api import async_playwright, Browser as PlaywrightBrowser, Page as PlaywrightPage, BrowserContext
from test_framework.browser.models import BrowserState, BrowserStateSummary
from test_framework.dom.models import DOMState, DOMNode, NodeType, DOMSelectorMap, SerializedDOMState

logger = logging.getLogger(__name__)


class PlaywrightBrowserAdapter:
    """
    Playwright 浏览器适配器
    提供与 browser-use 兼容的接口
    """
    
    def __init__(
        self,
        headless: bool = True,
        window_size: Optional[Dict[str, int]] = None,
        executable_path: Optional[str] = None,
        highlight_elements: bool = True,
        wait_for_network_idle: bool = True,
        enable_screenshots: bool = True,
        enable_trace: bool = False,
        trace_dir: Optional[Path] = None,
    ):
        """
        初始化适配器
        
        Args:
            headless: 是否无头模式
            window_size: 窗口大小 {'width': 1920, 'height': 1080}
            executable_path: 浏览器可执行文件路径
            highlight_elements: 是否高亮元素（默认 True）
            wait_for_network_idle: 是否等待网络空闲（默认 True）
            enable_screenshots: 是否启用截图（默认 True）
            enable_trace: 是否启用 trace 跟踪（默认 False）
            trace_dir: trace 文件保存目录
        """
        self.headless = headless
        self.window_size = window_size or {'width': 1440, 'height': 900}
        self.executable_path = executable_path
        self.highlight_elements = highlight_elements
        self.wait_for_network_idle = wait_for_network_idle
        self.enable_screenshots = enable_screenshots
        self.enable_trace = enable_trace
        self.trace_dir = trace_dir
        
        self._playwright = None
        self._browser: Optional[PlaywrightBrowser] = None
        self._context: Optional[BrowserContext] = None
        self._pages: list[PlaywrightPage] = []  # 所有页面列表
        self._current_page_index: int = 0  # 当前页面索引
        
        self._is_started = False
        self._trace_path: Optional[Path] = None
        
        # 用于收集 console 和网络错误
        self._console_messages: list[dict] = []
        self._network_errors: list[dict] = []
        
        # 页面状态管理：保存每个页面的URL和标题
        self._page_states: dict[str, dict] = {}  # key: page_id, value: {'url': str, 'title': str, 'last_activity': datetime}
        
        # browser-use 兼容层：添加 cdp_client 属性（Playwright 不使用，但为兼容性保留）
        self.cdp_client = None  # type: ignore
    
    async def start(self):
        """启动浏览器"""
        if self._is_started:
            logger.warning("浏览器已经启动")
            return
        
        logger.info("启动 Playwright 浏览器...")
        
        try:
            # 启动 Playwright
            self._playwright = await async_playwright().start()
            
            # 启动浏览器
            launch_options: dict[str, Any] = {
                'headless': self.headless,
            }
            
            if self.executable_path:
                launch_options['executable_path'] = self.executable_path
            
            self._browser = await self._playwright.chromium.launch(**launch_options)
            
            # 创建上下文
            context_options: dict[str, Any] = {
                'viewport': {
                    'width': self.window_size['width'],
                    'height': self.window_size['height']
                }
            }
            
            self._context = await self._browser.new_context(**context_options)
            
            # 创建页面
            self._page = await self._context.new_page()
            
            # 设置事件监听器（console 和网络错误）
            self._setup_event_listeners(self._page)
            
            # 启动 trace（如果启用）
            if self.enable_trace and self.trace_dir:
                await self._start_trace()
            
            self._is_started = True
            logger.info(f"✅ Playwright 浏览器已启动 (headless={self.headless}, trace={self.enable_trace})")
            
        except Exception as e:
            logger.error(f"启动浏览器失败: {e}")
            await self.close()
            raise
    
    async def close(self):
        """关闭浏览器"""
        if not self._is_started:
            return
        
        logger.info("关闭 Playwright 浏览器...")
        
        try:
            # 停止 trace（如果已启动）
            if self.enable_trace and self._context:
                await self._stop_trace()
            
            if self._page:
                await self._page.close()
            if self._context:
                await self._context.close()
            if self._browser:
                await self._browser.close()
            if self._playwright:
                await self._playwright.stop()
        except Exception as e:
            logger.error(f"关闭浏览器时出错: {e}")
        finally:
            self._page = None
            self._context = None
            self._browser = None
            self._playwright = None
            self._is_started = False
            logger.info("✅ 浏览器已关闭")
    
    async def kill(self):
        """强制关闭浏览器（别名）"""
        await self.close()
    
    async def navigate_to(self, url: str, wait_until: str = "networkidle") -> None:
        """
        导航到 URL
        
        Args:
            url: 目标 URL
            wait_until: 等待条件 ('load', 'domcontentloaded', 'networkidle', 'commit')
                       默认 'networkidle' 以确保页面完全加载
        """
        if not self._page:
            raise RuntimeError("浏览器未启动")
        
        from typing import cast, Literal
        
        # 如果配置了等待网络空闲，强制使用 networkidle
        if self.wait_for_network_idle and wait_until != "networkidle":
            wait_until = "networkidle"
            logger.debug("已启用网络空闲等待，wait_until 设置为 'networkidle'")
        
        logger.info(f"导航到: {url} (等待: {wait_until})")
        # 类型转换以满足 Playwright 的 Literal 类型要求
        wait_option = cast(Literal['commit', 'domcontentloaded', 'load', 'networkidle'], wait_until)
        
        # 设置超时时间：networkidle 使用60秒，其他使用30秒
        timeout = 60000 if wait_option == 'networkidle' else 30000
        
        try:
            await self._page.goto(url, wait_until=wait_option, timeout=timeout)
        except Exception as e:
            # 如果 networkidle 超时，降级到 load 策略
            if wait_option == 'networkidle' and 'timeout' in str(e).lower():
                logger.warning(f"networkidle 超时，降级到 load 策略: {e}")
                wait_option = cast(Literal['load'], 'load')
                await self._page.goto(url, wait_until=wait_option, timeout=30000)
            else:
                raise
        
        # 等待页面稳定
        await asyncio.sleep(1)
    
    async def get_current_page(self) -> PlaywrightPage:
        """获取当前页面"""
        if not self._page:
            raise RuntimeError("浏览器未启动")
        return self._page
    
    async def get_browser_state_summary(self, include_screenshot: bool = False) -> BrowserState:
        """
        获取浏览器状态摘要
        
        Args:
            include_screenshot: 是否包含截图（暂不支持）
        """
        if not self._page:
            raise RuntimeError("浏览器未启动")
        
        url = self._page.url
        title = await self._page.title()
        
        # 提取实际的 DOM 元素
        dom_state = await self._extract_dom_state()
        
        summary = BrowserState(
            url=url,
            title=title,
            dom_state=dom_state,
            screenshot=None,
            tabs=[],
        )
        
        return summary
    
    async def _extract_dom_state(self) -> DOMState:
        """提取页面的DOM状态（简化版本）"""
        
        if not self._page:
            return DOMState(selector_map={})
        
        try:
            # 使用 Playwright 的 evaluate 提取可交互元素
            elements_data = await self._page.evaluate("""
                () => {
                    const interactiveSelectors = [
                        'a[href]', 'button', 'input', 'select', 'textarea',
                        '[onclick]', '[role="button"]', '[role="link"]',
                        '[role="tab"]', '[role="menuitem"]', '[tabindex]:not([tabindex="-1"])'
                    ];
                    
                    const elements = [];
                    const selector = interactiveSelectors.join(', ');
                    const nodes = document.querySelectorAll(selector);
                    
                    nodes.forEach((el, index) => {
                        if (index >= 1000) return; // 限制最多1000个元素
                        
                        const rect = el.getBoundingClientRect();
                        // 只包含可见元素
                        if (rect.width === 0 || rect.height === 0) return;
                        if (rect.top > window.innerHeight + 1000) return; // 跳过太靠下的元素
                        
                        // 获取所有子文本（递归）
                        function getAllText(node, maxDepth) {
                            if (maxDepth <= 0) return '';
                            let text = '';
                            if (node.nodeType === 3) { // TEXT_NODE
                                text += node.textContent || '';
                            } else {
                                for (let child of node.childNodes) {
                                    text += getAllText(child, maxDepth - 1);
                                }
                            }
                            return text.trim();
                        }
                        
                        elements.push({
                            index: index,
                            tag: el.tagName.toLowerCase(),
                            text: el.innerText || el.textContent || el.value || '',
                            allText: getAllText(el, 5), // 获取所有子文本（深度5）
                            attributes: {
                                id: el.id || '',
                                name: el.name || '',
                                type: el.type || '',
                                placeholder: el.placeholder || '',
                                value: el.value || '',
                                href: el.href || '',
                                'aria-label': el.getAttribute('aria-label') || '',
                                class: el.className || '',
                            },
                            selector: el.id ? `#${el.id}` : '',
                            visible: rect.width > 0 && rect.height > 0,
                        });
                    });
                    
                    return elements;
                }
            """)
            
            # 构建 selector_map
            selector_map: DOMSelectorMap = {}
            
            for elem_data in elements_data:
                # 创建最小化的 DOMNode
                # 只包含 ElementMatcher 需要的字段
                all_text = elem_data.get('allText', elem_data['text'])
                
                # 创建文本节点作为子节点（这样 get_all_children_text 可以工作）
                text_node = DOMNode(
                    node_id=elem_data['index'] * 10000,  # 避免ID冲突
                    backend_node_id=elem_data['index'] * 10000,
                    node_type=NodeType.TEXT_NODE,
                    node_name='#text',
                    node_value=all_text[:500],  # 限制长度
                    attributes={},
                    is_visible=True,
                    target_id='',
                    frame_id=None,
                    session_id=None,
                )
                
                node = DOMNode(
                    node_id=elem_data['index'],
                    backend_node_id=elem_data['index'],
                    node_type=NodeType.ELEMENT_NODE,
                    node_name=elem_data['tag'].upper(),
                    node_value='',
                    attributes=elem_data['attributes'],
                    is_visible=elem_data['visible'],
                    target_id='',  # 简化版
                    frame_id=None,
                    session_id=None,
                    children_nodes=[text_node],  # 添加文本节点作为子节点
                )
                
                # 缓存文本
                node._cached_text = all_text
                
                # 添加到 selector_map
                selector_map[elem_data['index']] = node
            
            logger.debug(f"✅ 提取到 {len(selector_map)} 个可交互元素")
            
            return DOMState(
                selector_map=selector_map,
                root=None  # 简化版不构建完整树
            )
            
        except Exception as e:
            logger.warning(f"提取 DOM 状态失败: {e}")
            return DOMState(selector_map={})
    
    @property
    def page(self) -> Optional[PlaywrightPage]:
        """获取 Playwright 页面对象（兼容旧接口）"""
        return self.current_page
    
    @property
    def browser(self) -> Optional[PlaywrightBrowser]:
        """获取 Playwright 浏览器对象"""
        return self._browser
    
    @property
    def context(self) -> Optional[BrowserContext]:
        """获取 Playwright 上下文对象"""
        return self._context
    
    def is_started(self) -> bool:
        """检查浏览器是否已启动"""
        return self._is_started
    
    async def highlight_element(self, selector: str, duration: int = 800) -> None:
        """
        高亮显示元素
        
        Args:
            selector: 元素选择器（支持 CSS 选择器或 Playwright text= 选择器）
            duration: 高亮持续时间（毫秒），默认 800ms
        """
        if not self.highlight_elements or not self._page:
            return
        
        try:
            # 首先尝试使用 Playwright 的 locator 定位元素
            locator = self._page.locator(selector)
            count = await locator.count()
            
            if count > 0:
                # 高亮脚本：添加红色边框和背景
                highlight_script = """
                (element, duration) => {
                    if (element) {
                        const originalBorder = element.style.border;
                        const originalOutline = element.style.outline;
                        const originalBackground = element.style.background;
                        
                        element.style.border = '3px solid red';
                        element.style.outline = '3px solid orange';
                        element.style.background = 'rgba(255, 255, 0, 0.3)';
                        
                        setTimeout(() => {
                            element.style.border = originalBorder;
                            element.style.outline = originalOutline;
                            element.style.background = originalBackground;
                        }, duration);
                    }
                }
                """
                # 对每个匹配的元素执行高亮
                await locator.first.evaluate(highlight_script, duration)
                logger.debug(f"✨ 已高亮元素: {selector[:50]}")
        except Exception as e:
            logger.debug(f"高亮元素失败: {e}")
    
    def _setup_event_listeners(self, page: PlaywrightPage):
        """设置 console 和网络请求监听器"""
        if not page:
            return
        
        # 监听 console 消息
        page.on("console", self._on_console_message)
        
        # 监听网络请求失败
        page.on("requestfailed", self._on_request_failed)
        
        # 监听页面关闭事件
        page.on("close", lambda: self._on_page_closed(page))
        
        logger.debug(f"✅ 已设置页面 {id(page)} 的 console 和网络监听器")
    
    def _on_page_closed(self, page: PlaywrightPage):
        """处理页面关闭事件"""
        if page in self._pages:
            self._pages.remove(page)
            # 更新当前页面索引
            if self._current_page_index >= len(self._pages):
                self._current_page_index = max(0, len(self._pages) - 1)
            logger.info(f"✅ 页面已关闭，剩余页面数: {len(self._pages)}")
    
    def _on_console_message(self, msg):
        """处理 console 消息"""
        try:
            # 收集所有 console 消息，特别是 error 和 warning
            msg_type = msg.type
            if msg_type in ['error', 'warning']:
                self._console_messages.append({
                    'type': msg_type,
                    'text': msg.text,
                    'location': msg.location if hasattr(msg, 'location') else None,
                })
                if msg_type == 'error':
                    logger.debug(f"⚠️ Console Error: {msg.text}")
        except Exception as e:
            logger.debug(f"处理 console 消息失败: {e}")
    
    def _on_request_failed(self, request):
        """处理网络请求失败"""
        try:
            failure = request.failure
            self._network_errors.append({
                'url': request.url,
                'method': request.method,
                'error': failure if failure else 'Unknown error',
            })
            logger.debug(f"⚠️ Network Error: {request.method} {request.url} - {failure}")
        except Exception as e:
            logger.debug(f"处理网络错误失败: {e}")
    
    async def _start_trace(self):
        """启动 trace 跟踪"""
        if not self._context or not self.trace_dir:
            return
        
        try:
            # 确保 trace 目录存在
            self.trace_dir.mkdir(parents=True, exist_ok=True)
            
            # 生成 trace 文件名
            from datetime import datetime
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self._trace_path = self.trace_dir / f"trace_{timestamp}.zip"
            
            # 启动 trace
            await self._context.tracing.start(
                screenshots=True,
                snapshots=True,
                sources=True
            )
            
            logger.info(f"✅ Trace 已启动: {self._trace_path}")
        except Exception as e:
            logger.error(f"启动 trace 失败: {e}")
            self._trace_path = None
    
    async def _stop_trace(self):
        """停止 trace 跟踪并保存"""
        if not self._context or not self._trace_path:
            return
        
        try:
            await self._context.tracing.stop(path=str(self._trace_path))
            logger.info(f"✅ Trace 已保存: {self._trace_path}")
        except Exception as e:
            logger.error(f"停止 trace 失败: {e}")
    
    def get_console_messages(self) -> list[dict]:
        """获取收集的 console 消息"""
        return self._console_messages.copy()
    
    def get_network_errors(self) -> list[dict]:
        """获取收集的网络错误"""
        return self._network_errors.copy()
    
    def get_trace_path(self) -> Optional[Path]:
        """获取 trace 文件路径"""
        return self._trace_path
    
    def clear_logs(self):
        """清空收集的日志"""
        self._console_messages.clear()
        self._network_errors.clear()


# 为了兼容性，提供一个别名
Browser = PlaywrightBrowserAdapter

