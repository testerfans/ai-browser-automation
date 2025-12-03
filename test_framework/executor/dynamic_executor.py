"""
动态执行器（新架构）
实现步骤级动态处理：解析、匹配、执行一体化
"""

import asyncio
import base64
import logging
import time
from datetime import datetime
from typing import Optional, List, Dict, Any

from test_framework.llm.base import BaseLLM
from test_framework.browser.models import BrowserState
from test_framework.browser.actions import BrowserActions

from test_framework.browser.adapter import PlaywrightBrowserAdapter
from test_framework.models.test_case import NaturalLanguageCase, ActionType
from test_framework.models.execution_result import TestResult, StepResult, ExecutionStatus
from test_framework.storage.case_storage import TestCaseStorage
from test_framework.executor.assertion_engine import AssertionEngine
from test_framework.report.generator import ReportGenerator
from test_framework.parser.natural_language_parser import NaturalLanguageParser
from test_framework.generator.element_matcher import ElementMatcher

logger = logging.getLogger(__name__)


class DynamicExecutor:
    """
    动态执行器 - 步骤级实时处理（新架构核心类）
    
    核心特点：
    1. 自然语言用例作为唯一输入
    2. 每个步骤独立动态处理（解析→匹配→执行）
    3. 无需提前生成精准用例
    4. 真正的动态执行
    """
    
    def __init__(
        self,
        browser: PlaywrightBrowserAdapter,
        actions: BrowserActions,
        llm: BaseLLM,
        parser: NaturalLanguageParser,
        storage: Optional[TestCaseStorage] = None,
        assertion_engine: Optional[AssertionEngine] = None,
        report_generator: Optional[ReportGenerator] = None,
        enable_screenshots: bool = True,
    ):
        """
        初始化动态执行器
        
        Args:
            browser: PlaywrightBrowserAdapter 实例
            actions: BrowserActions 实例
            llm: LLM 模型
            parser: 自然语言解析器
            storage: 用例存储（可选）
            assertion_engine: 断言引擎（可选）
            report_generator: 报告生成器（可选）
            enable_screenshots: 是否启用截图
        """
        self.browser = browser
        self.actions = actions
        self.llm = llm
        self.parser = parser
        self.matcher = ElementMatcher(browser=self.browser, llm=self.llm)
        self.storage = storage
        self.assertion_engine = assertion_engine or AssertionEngine(self.browser)  # type: ignore
        self.report_generator = report_generator
        self.enable_screenshots = enable_screenshots
        self._screenshots: List[str] = []
        self._context: Dict[str, Any] = {}  # 执行上下文
    
    async def execute(
        self,
        natural_case: NaturalLanguageCase,
        capture_screenshots: bool = True,
    ) -> TestResult:
        """
        执行自然语言用例（步骤级动态处理）
        
        这是新架构的核心方法：
        1. 遍历自然语言步骤
        2. 每个步骤：解析 → 获取状态 → 匹配 → 执行
        3. 执行断言（基于最新状态）
        
        Args:
            natural_case: 自然语言用例
            capture_screenshots: 是否捕获截图
        
        Returns:
            TestResult: 执行结果
        """
        start_time = time.time()
        self._screenshots = []
        self._context = {}
        
        result = TestResult(
            test_case_name=natural_case.name,
            status=ExecutionStatus.RUNNING,
            start_time=datetime.now(),
        )
        
        logger.info(f"开始执行测试用例（动态处理）: {natural_case.name}")
        logger.info(f"  自然语言步骤数: {len(natural_case.steps)}")
        logger.info(f"  断言数: {len(natural_case.assertions)}")
        
        try:
            # 🔧 第一步：解析变量定义（将 @phone("CN") 转换为实际值）
            resolved_variables = {}
            if natural_case.variables:
                logger.info(f"")
                logger.info(f"{'='*60}")
                logger.info(f"解析变量定义，共 {len(natural_case.variables)} 个")
                logger.info(f"{'='*60}")
                try:
                    resolved_variables = await self.parser.variable_resolver.resolve_variables(
                        natural_case.variables
                    )
                    logger.info(f"✅ 变量解析完成:")
                    for var_name, var_value in resolved_variables.items():
                        logger.info(f"   {var_name} = {var_value}")
                except Exception as e:
                    logger.error(f"❌ 变量解析失败: {e}")
                    raise
            
            # 🔄 步骤级动态处理循环
            for i, natural_step in enumerate(natural_case.steps, 1):
                logger.info(f"")
                logger.info(f"{'='*60}")
                logger.info(f"处理步骤 {i}/{len(natural_case.steps)}: {natural_step}")
                logger.info(f"{'='*60}")
                
                # 处理单个步骤
                step_result = await self._process_single_step(
                    natural_step=natural_step,
                    step_number=i,
                    variables=resolved_variables  # 使用已解析的变量
                )
                
                result.steps.append(step_result)
                
                # 捕获截图（步骤执行后）
                if self.enable_screenshots and capture_screenshots:
                    try:
                        screenshot_b64 = await self._capture_screenshot()
                        if screenshot_b64:
                            self._screenshots.append(screenshot_b64)
                            step_result.screenshot_path = f"data:image/png;base64,{screenshot_b64}"
                    except Exception as e:
                        logger.warning(f"捕获截图失败: {e}")
                
                # 如果步骤失败，停止执行
                if step_result.status == ExecutionStatus.FAILED:
                    result.status = ExecutionStatus.FAILED
                    result.error_message = step_result.error_message
                    break
                
                # 更新上下文
                self._context[f"step_{i}_result"] = step_result
            
            # 🎯 执行断言
            if result.status != ExecutionStatus.FAILED and natural_case.assertions:
                logger.info(f"")
                logger.info(f"{'='*60}")
                logger.info(f"执行断言，共 {len(natural_case.assertions)} 个")
                logger.info(f"{'='*60}")
                
                # 等待页面完全加载
                await asyncio.sleep(3)
                
                # 获取最新页面状态
                browser_state = await self.browser.get_browser_state_summary()
                logger.info(f"📊 断言执行前页面状态: URL={browser_state.url}")
                
                for i, natural_assertion in enumerate(natural_case.assertions, 1):
                    logger.info(f"")
                    logger.info(f"🔍 执行断言 {i}/{len(natural_case.assertions)}: {natural_assertion}")
                    
                    try:
                        # 替换断言中的变量引用
                        if resolved_variables:
                            natural_assertion = self.parser.variable_resolver._replace_var_refs(
                                natural_assertion, resolved_variables
                            )
                            logger.debug(f"  → 变量替换后: {natural_assertion}")
                        
                        # 动态解析断言
                        assertion = await self.parser.parse_single_assertion(natural_assertion)
                        
                        # 执行断言
                        passed, error_msg = await self.assertion_engine.execute_assertion(
                            assertion,
                            browser_state
                        )
                        
                        if passed:
                            logger.info(f"✅ 断言 {i} 通过")
                        else:
                            logger.error(f"❌ 断言 {i} 失败")
                            logger.error(f"   失败原因: {error_msg}")
                            result.status = ExecutionStatus.FAILED
                            result.error_message = f"断言失败: {error_msg}"
                            break
                    except Exception as e:
                        logger.error(f"❌ 断言 {i} 执行异常: {e}")
                        result.status = ExecutionStatus.FAILED
                        result.error_message = f"断言执行异常: {str(e)}"
                        break
            
            # 如果所有步骤和断言都成功
            if result.status == ExecutionStatus.RUNNING:
                result.status = ExecutionStatus.PASSED
        
        except Exception as e:
            result.status = ExecutionStatus.ERROR
            result.error_message = str(e)
            logger.error(f"执行用例失败: {e}", exc_info=True)
        
        finally:
            end_time = time.time()
            result.duration = end_time - start_time
            result.end_time = datetime.now()
            result.screenshots = self._screenshots.copy()
            
            # 收集 trace 数据
            console_messages = []
            network_errors = []
            trace_path = None
            
            if hasattr(self.browser, 'get_console_messages'):
                console_messages = self.browser.get_console_messages()  # type: ignore
            if hasattr(self.browser, 'get_network_errors'):
                network_errors = self.browser.get_network_errors()  # type: ignore
            if hasattr(self.browser, 'get_trace_path'):
                trace_path = self.browser.get_trace_path()  # type: ignore
            
            # 保存用例数据
            if self.report_generator:
                try:
                    json_relative_path = await self.report_generator.save_case_data(  # type: ignore
                        test_result=result,
                        natural_case=natural_case,
                        structured_case=None,  # 新架构不生成完整的结构化用例
                        precise_case=None,  # 新架构不生成精准用例
                        browser_screenshots=self._screenshots,
                        console_messages=console_messages,  # type: ignore
                        network_errors=network_errors,  # type: ignore
                        trace_path=trace_path,  # type: ignore
                    )
                    result.json_report_path = json_relative_path  # type: ignore
                    logger.info(f"用例数据已保存: {json_relative_path}")
                except Exception as e:
                    logger.warning(f"保存用例数据失败: {e}")
            
            logger.info(f"")
            logger.info(f"用例执行完成: {natural_case.name}")
            logger.info(f"  状态: {result.status.value}")
            logger.info(f"  耗时: {result.duration:.2f}秒")
            logger.info(f"  步骤数: {len(result.steps)}")
        
        return result
    
    async def _process_single_step(
        self,
        natural_step: str,
        step_number: int,
        variables: Dict[str, Any]
    ) -> StepResult:
        """
        处理单个自然语言步骤（核心方法）
        
        流程：
        1. 替换步骤中的变量引用（${var}）
        2. LLM解析单个步骤 → 结构化步骤
        3. 获取当前页面状态
        4. 元素匹配 → 精准步骤
        5. 执行精准步骤
        6. 监控页面变化
        
        Args:
            natural_step: 自然语言步骤
            step_number: 步骤编号
            variables: 已解析的变量字典（变量名 -> 实际值）
        
        Returns:
            StepResult: 步骤执行结果
        """
        step_start = time.time()
        step_result = StepResult(
            step_number=step_number,
            action="",  # 稍后填充
            status=ExecutionStatus.RUNNING,
            timestamp=datetime.now(),
        )
        
        try:
            # 0️⃣ 替换步骤中的变量引用（${var} → 实际值）
            if variables:
                natural_step = self.parser.variable_resolver._replace_var_refs(
                    natural_step, variables
                )
                logger.debug(f"  → 变量替换后: {natural_step}")
            
            # 1️⃣ LLM解析单个步骤
            logger.debug("  → 阶段1: LLM解析单个步骤...")
            structured_step = await self.parser.parse_single_step(
                natural_step,
                context=self._context
            )
            logger.debug(f"  → 结构化步骤: {structured_step.action.value} - {structured_step.element_name}")
            
            step_result.action = structured_step.action.value
            step_result.element_name = structured_step.element_name
            step_result.value = structured_step.value  # type: ignore
            step_result.url = structured_step.url  # type: ignore
            
            # 2️⃣ 获取当前页面状态
            logger.debug("  → 阶段2: 获取当前页面状态...")
            before_state: BrowserState = await self.browser.get_browser_state_summary()
            logger.debug(f"  → 当前URL: {before_state.url}")
            
            # 3️⃣ 元素匹配（如果需要）
            element_index = None
            if structured_step.element_name:
                logger.debug(f"  → 阶段3: 匹配元素 '{structured_step.element_name}'...")
                try:
                    element_match = await self.matcher.match(
                        structured_step.element_name,
                        before_state
                    )
                    element_index = element_match.index
                    logger.debug(f"  → 元素索引: {element_index}, 置信度: {element_match.confidence:.2f}")
                except Exception as e:
                    logger.debug(f"  → 元素匹配失败: {e}, 将使用AI辅助")
            
            # 4️⃣ 执行步骤
            logger.debug("  → 阶段4: 执行步骤...")
            await self._execute_action(
                action=structured_step.action,
                element_index=element_index,
                element_name=structured_step.element_name,
                value=structured_step.value,
                url=structured_step.url
            )
            
            step_result.status = ExecutionStatus.PASSED
            logger.info(f"✅ 步骤执行成功")
            
            # 5️⃣ 监控页面变化
            logger.debug("  → 阶段5: 监控页面变化...")
            after_state = await self.browser.get_browser_state_summary()
            if after_state.url != before_state.url:
                logger.info(f"🔄 页面跳转: {before_state.url} → {after_state.url}")
        
        except Exception as e:
            step_result.status = ExecutionStatus.FAILED
            step_result.error_message = str(e)
            logger.error(f"❌ 步骤执行失败: {e}")
        
        finally:
            step_result.duration = time.time() - step_start
        
        return step_result
    
    async def _execute_action(
        self,
        action: ActionType,
        element_index: Optional[int],
        element_name: Optional[str],
        value: Optional[str],
        url: Optional[str]
    ):
        """
        执行具体的操作
        
        策略：
        1. 优先使用精准索引（如果有）
        2. 降级使用 AI 辅助（Playwright 智能选择器）
        """
        if action == ActionType.NAVIGATE:
            if url:
                page = await self.browser.get_current_page()
                if page:
                    await page.goto(url, wait_until="networkidle")  # type: ignore
                    logger.info(f"  ✅ 已导航到: {url}")
                else:
                    await self.actions.navigate(url=url)
                    logger.info(f"  ✅ 已导航到: {url}")
        
        elif action == ActionType.CLICK:
            # 策略1: 使用精准索引
            if element_index is not None:
                try:
                    await self._click_with_playwright(element_name, element_index)
                    return
                except Exception as e:
                    logger.debug(f"精准点击失败: {e}, 降级到AI辅助")
            
            # 策略2: AI 辅助点击
            if element_name:
                await self._ai_click(element_name)
        
        elif action == ActionType.INPUT:
            # 策略1: 使用精准索引
            if element_index is not None and value:
                try:
                    await self._input_with_playwright(element_name, value, element_index)
                    return
                except Exception as e:
                    logger.debug(f"精准输入失败: {e}, 降级到AI辅助")
            
            # 策略2: AI 辅助输入
            if element_name and value:
                await self._ai_input(element_name, value)
        
        elif action == ActionType.SELECT:
            if element_index is not None and value:
                await self.actions.select_dropdown(index=element_index, text=value)
                logger.info(f"  ✅ 已选择: {value} (元素: {element_name})")
        
        elif action == ActionType.WAIT:
            timeout = 1 if not value else int(value)
            await asyncio.sleep(timeout)
            logger.info(f"  ✅ 已等待 {timeout} 秒")
        
        elif action == ActionType.SCROLL:
            page = await self.browser.get_current_page()
            if page:
                # 解析滚动方向和距离
                if value and "上" in value:
                    await page.evaluate("window.scrollBy(0, -500)")  # type: ignore
                    logger.info(f"  ✅ 向上滚动")
                elif value and "下" in value:
                    await page.evaluate("window.scrollBy(0, 500)")  # type: ignore
                    logger.info(f"  ✅ 向下滚动")
                elif value and "顶部" in value:
                    await page.evaluate("window.scrollTo(0, 0)")  # type: ignore
                    logger.info(f"  ✅ 滚动到顶部")
                elif value and "底部" in value:
                    await page.evaluate("window.scrollTo(0, document.body.scrollHeight)")  # type: ignore
                    logger.info(f"  ✅ 滚动到底部")
        
        else:
            logger.warning(f"  ⚠️ 暂不支持的操作: {action.value}")
    
    async def _click_with_playwright(self, element_name: Optional[str], element_index: int):
        """使用 Playwright 直接点击（通过索引）"""
        page = await self.browser.get_current_page()
        if not page:
            raise RuntimeError("无法获取当前页面")
        
        # 通过 browser-use 的索引映射获取选择器
        browser_state = await self.browser.get_browser_state_summary()
        if element_index in browser_state.dom_state.selector_map:
            selector = browser_state.dom_state.selector_map[element_index]
            locator = page.locator(selector).first  # type: ignore
            
            # 高亮元素
            if hasattr(self.browser, 'highlight_element'):
                await self.browser.highlight_element(selector, duration=800)  # type: ignore
            
            await locator.click()
            
            # 根据元素类型决定等待时间
            element_name_lower = (element_name or "").lower()
            if any(keyword in element_name_lower for keyword in ["登录", "提交", "确认", "login", "submit", "confirm"]):
                await asyncio.sleep(3)
                logger.debug(f"  登录/提交按钮，等待 3 秒")
            else:
                await asyncio.sleep(1)
            
            logger.info(f"  ✅ 已点击元素: {element_name} (索引: {element_index})")
        else:
            raise ValueError(f"索引 {element_index} 不存在于 selector_map 中")
    
    async def _input_with_playwright(self, element_name: Optional[str], value: str, element_index: int):
        """使用 Playwright 直接输入（通过索引）"""
        page = await self.browser.get_current_page()
        if not page:
            raise RuntimeError("无法获取当前页面")
        
        # 通过 browser-use 的索引映射获取选择器
        browser_state = await self.browser.get_browser_state_summary()
        if element_index in browser_state.dom_state.selector_map:
            selector = browser_state.dom_state.selector_map[element_index]
            locator = page.locator(selector).first  # type: ignore
            
            # 高亮元素
            if hasattr(self.browser, 'highlight_element'):
                await self.browser.highlight_element(selector, duration=800)  # type: ignore
            
            await locator.fill(value)
            await asyncio.sleep(0.5)
            
            logger.info(f"  ✅ 已输入: {value} (元素: {element_name}, 索引: {element_index})")
        else:
            raise ValueError(f"索引 {element_index} 不存在于 selector_map 中")
    
    async def _ai_click(self, element_name: str):
        """AI 辅助点击（使用 Playwright 智能选择器）"""
        page = await self.browser.get_current_page()
        if not page:
            raise RuntimeError("无法获取当前页面")
        
        # 点击操作：优先匹配按钮
        selectors_to_try = [
            f'button:has-text("{element_name}")',  # 按钮精确文本
            f'button:has-text(/.*{element_name}.*/i)',  # 按钮模糊文本
            f'text="{element_name}"',  # 精确文本
            f':has-text("{element_name}")',  # 任意元素
            f'[aria-label*="{element_name}"]',  # aria-label
        ]
        
        element = None
        selected_selector = None
        for selector in selectors_to_try:
            try:
                locator = page.locator(selector).first  # type: ignore
                count = await locator.count()
                if count > 0:
                    is_visible = await locator.is_visible()
                    if is_visible:
                        element = locator
                        selected_selector = selector
                        logger.debug(f"  找到元素使用选择器: {selector}")
                        break
            except Exception as e:
                logger.debug(f"  选择器 {selector} 失败: {e}")
                continue
        
        if element is None:
            raise ValueError(f"无法找到元素: {element_name}")
        
        # 高亮元素
        if selected_selector and hasattr(self.browser, 'highlight_element'):
            await self.browser.highlight_element(selected_selector, duration=800)  # type: ignore
        
        await element.click()
        
        # 根据元素类型决定等待时间
        element_name_lower = element_name.lower()
        if any(keyword in element_name_lower for keyword in ["登录", "提交", "确认", "login", "submit", "confirm"]):
            await asyncio.sleep(3)
            logger.debug(f"  登录/提交按钮，等待 3 秒")
        else:
            await asyncio.sleep(1)
        
        logger.info(f"  ✅ 已点击元素: {element_name} (AI辅助)")
    
    async def _ai_input(self, element_name: str, value: str):
        """AI 辅助输入（使用 Playwright 智能选择器）"""
        page = await self.browser.get_current_page()
        if not page:
            raise RuntimeError("无法获取当前页面")
        
        # 输入操作：优先匹配 input/textarea 元素
        selectors_to_try = [
            f'input[placeholder*="{element_name}"]',  # placeholder
            f'textarea[placeholder*="{element_name}"]',
            f'input[name*="{element_name}"]',  # name 属性
            f'input[aria-label*="{element_name}"]',  # aria-label
            f'input:has-text("{element_name}")',  # input 文本
            f'textarea:has-text("{element_name}")',
        ]
        
        element = None
        selected_selector = None
        for selector in selectors_to_try:
            try:
                locator = page.locator(selector).first  # type: ignore
                count = await locator.count()
                if count > 0:
                    is_visible = await locator.is_visible()
                    if is_visible:
                        element = locator
                        selected_selector = selector
                        logger.debug(f"  找到元素使用选择器: {selector}")
                        break
            except Exception as e:
                logger.debug(f"  选择器 {selector} 失败: {e}")
                continue
        
        if element is None:
            raise ValueError(f"无法找到输入元素: {element_name}")
        
        # 高亮元素
        if selected_selector and hasattr(self.browser, 'highlight_element'):
            await self.browser.highlight_element(selected_selector, duration=800)  # type: ignore
        
        await element.fill(value)
        await asyncio.sleep(0.5)
        
        logger.info(f"  ✅ 已输入: {value} (元素: {element_name}, AI辅助)")
    
    async def _capture_screenshot(self) -> Optional[str]:
        """捕获当前页面截图"""
        try:
            page = await self.browser.get_current_page()  # type: ignore
            if page is None:
                return None
            
            screenshot_bytes = await page.screenshot(type='png')  # type: ignore
            screenshot_b64 = base64.b64encode(screenshot_bytes).decode('utf-8')
            return screenshot_b64
        except Exception as e:
            logger.debug(f"截图失败: {e}")
            return None

