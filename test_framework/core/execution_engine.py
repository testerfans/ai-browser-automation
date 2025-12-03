"""
执行引擎（v3.0架构）

负责用例执行和动作执行
- 用例级别：协调DOM、识别、执行、断言引擎，执行完整用例
- 动作级别：根据Action对象执行单个操作
支持Top 3定位器的自动重试机制
"""

import asyncio
import base64
import json
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List

from playwright.async_api import Page

from test_framework.models.action import Action, ActionType, Locator
from test_framework.models.test_case import NaturalLanguageCase
from test_framework.models.execution_result import TestResult, StepResult, ExecutionStatus
from test_framework.dom.models import DOMState
from test_framework.core.dom_processing_engine import DOMProcessingEngine, DOMStrategy
from test_framework.core.recognition_engine import RecognitionEngine
from test_framework.core.assertion_engine import AssertionEngine
from test_framework.report.generator import ReportGenerator
from test_framework.dom.serializer import DOMSerializer

logger = logging.getLogger(__name__)


class ExecutionEngine:
    """
    执行引擎
    
    职责：
    1. 用例级别：执行完整测试用例（协调多个引擎）
    2. 动作级别：根据Action对象执行单个操作
    支持Top 3定位器的自动重试机制
    定位器优先级：data-test-id → CSS → XPath → 索引
    支持基于执行结果的动态调整机制
    """
    
    def __init__(
        self,
        browser=None,
        highlight_elements: bool = True,
        dom_engine: Optional[DOMProcessingEngine] = None,
        recognition_engine: Optional[RecognitionEngine] = None,
        assertion_engine: Optional[AssertionEngine] = None,
        report_generator: Optional[ReportGenerator] = None,
        enable_dom_recording: bool = False,
        enable_screenshots: bool = True
    ):
        """
        初始化执行引擎
        
        Args:
            browser: 浏览器适配器（可选）
            highlight_elements: 是否启用元素高亮（从配置文件读取）
            dom_engine: DOM处理引擎（用例执行需要）
            recognition_engine: 识别引擎（用例执行需要）
            assertion_engine: 断言引擎（用例执行需要）
            report_generator: 报告生成器（可选）
            enable_dom_recording: 是否启用DOM记录
            enable_screenshots: 是否启用截图
        """
        self.browser = browser
        self.highlight_elements = highlight_elements
        
        # 用例执行相关（可选）
        self.dom_engine = dom_engine
        self.recognition_engine = recognition_engine
        self.assertion_engine = assertion_engine
        self.report_generator = report_generator
        self.enable_dom_recording = enable_dom_recording
        self.enable_screenshots = enable_screenshots
        self.dom_serializer = DOMSerializer() if enable_dom_recording else None
        
        # 动态调整机制相关
        self.execution_history = []  # 执行历史记录
        self.wait_time_learnings = {}  # 基于历史的等待时间学习
        self.default_wait_time = 1.0  # 默认等待时间
        self.min_wait_time = 0.1  # 最小等待时间
        self.max_wait_time = 10.0  # 最大等待时间
        self.retry_count = 3  # 默认重试次数
        
        # 智能回退机制相关
        self.step_history = []  # 步骤执行历史，用于回退
        self.max_rollback_steps = 2  # 最大回退步数
        
        # 基于动作类型的基础等待时间
        self.base_wait_times = {
            ActionType.NAVIGATE: 1.5,
            ActionType.CLICK: 0.8,
            ActionType.INPUT: 0.3,
            ActionType.SELECT: 1.0,
            ActionType.HOVER: 0.5,
            ActionType.GO_BACK: 1.0,
            ActionType.SCROLL_INTO_VIEW: 0.3,
            ActionType.SCROLL_PAGE: 0.5,
            ActionType.SCREENSHOT: 0.2,
            ActionType.WAIT: 0.0,
            ActionType.ASSERT: 0.5
        }
        
        # 回退策略映射
        self.rollback_strategies = {
            ActionType.NAVIGATE: self._rollback_navigate,
            ActionType.CLICK: self._rollback_click,
            ActionType.INPUT: self._rollback_input,
            ActionType.SELECT: self._rollback_select,
            ActionType.HOVER: self._rollback_hover,
            ActionType.SCROLL_INTO_VIEW: self._rollback_scroll,
            ActionType.SCROLL_PAGE: self._rollback_scroll,
        }
    
    async def execute_case(
        self,
        natural_case: NaturalLanguageCase,
        page: Page
    ) -> Dict[str, Any]:
        """
        执行单个测试用例（用例级别）
        
        Args:
            natural_case: 自然语言用例
            page: Playwright Page对象
            
        Returns:
            执行结果字典，包含：
            - case_name: 用例名称
            - status: 执行状态 ("passed", "failed", "error")
            - error: 错误信息（如果有）
            - test_result: TestResult对象
        """
        if not self.dom_engine or not self.recognition_engine or not self.assertion_engine:
            raise RuntimeError("用例执行需要初始化dom_engine、recognition_engine和assertion_engine")
        
        logger.info(f"\n{'='*60}\n处理用例: {natural_case.name}\n{'='*60}")
        
        if not page:
            logger.error("无法获取当前页面")
            return {
                "case_name": natural_case.name,
                "status": "error",
                "error": "No page available",
                "test_result": None
            }
        
        case_status = "passed"
        error_message = ""
        screenshots: List[str] = []
        step_results: List[StepResult] = []
        
        try:
            # 1. 执行步骤
            step_results, screenshots, case_status, error_message = await self._execute_steps(
                natural_case, page
            )
            
            # 2. 执行断言（如果步骤全部成功或允许失败继续）
            assertion_results: List[StepResult] = []
            assertion_screenshots: List[str] = []
            if case_status == "passed" or natural_case.failure_continue:
                assertion_failed, assertion_results, assertion_screenshots = await self._execute_assertions(
                    natural_case, page, len(step_results)
                )
                if assertion_failed:
                    case_status = "failed"
                    if not natural_case.failure_continue:
                        error_message = "Assertion failed"
            
            # 合并断言结果到步骤结果中
            step_results.extend(assertion_results)
            screenshots.extend(assertion_screenshots)
        
        except Exception as e:
            logger.error(f"用例执行异常: {e}", exc_info=True)
            case_status = "error"
            error_message = str(e)
        
        logger.info(f"\n用例结果: {case_status}")
        
        # 3. 构建测试结果并保存
        test_result = await self._build_and_save_test_result(
            natural_case, step_results, screenshots, case_status, error_message
        )
        
        return {
            "case_name": natural_case.name,
            "status": case_status,
            "error": error_message,
            "natural_case": natural_case,
            "test_result": test_result
        }
    
    async def execute(
        self,
        action: Action,
        page: Page,
        dom_state: Optional[DOMState] = None
    ) -> bool:
        """
        执行Action对象（动作级别）
        
        Args:
            action: Action对象（来自识别引擎）
            page: Playwright Page对象
            dom_state: 当前DOM状态（用于解析索引定位器）
            
        Returns:
            bool: 执行是否成功
        """
        try:
            logger.info(f"执行动作: {action.action_type} - {action.description}")
            
            # 根据action_type选择处理函数
            handler = self._get_handler(action.action_type)
            if not handler:
                logger.warning(f"未支持的操作类型: {action.action_type}")
                return False
            
            # 尝试Top 3定位器（按优先级排序）
            # 注意：locators已经按优先级排序（在RecognitionEngine中）
            # 如果action.locators是字符串列表（旧格式），转换为Locator对象
            locators = action.locators
            if locators and isinstance(locators[0], str):
                # 兼容旧格式：字符串列表
                from test_framework.models.action import Locator
                locators = [Locator(type="css", value=loc, confidence=0.8) for loc in locators]
            
            for locator in locators:
                try:
                    resolved_locator = self._resolve_locator(locator, dom_state)
                    if not resolved_locator:
                        continue
                    
                    # 执行操作前高亮元素（如果启用）
                    if self.highlight_elements:
                        await self._highlight_element(page, resolved_locator)
                    
                    # 执行操作
                    success = await handler(action, page, resolved_locator)
                    if success:
                        method = locator.metadata.get("method", locator.type) if hasattr(locator, 'metadata') else locator.type
                        logger.info(f"✅ 执行成功: {action.description} (定位方式: {method})")
                        
                        # 等待网络加载完成（所有动作执行后都需要等待）
                        await self._wait_for_network_idle(page, action.action_type)
                        
                        return True
                except Exception as e:
                    method = locator.metadata.get("method", locator.type) if hasattr(locator, 'metadata') else locator.type
                    logger.warning(f"定位器 {method} 执行失败: {e}")
                    continue
            
            # 所有定位器都失败
            logger.error(f"❌ 执行失败: {action.description}")
            return False
                
        except Exception as e:
            logger.error(f"动作执行失败: {e}", exc_info=True)
            return False
    
    async def _execute_steps(
        self,
        natural_case: NaturalLanguageCase,
        page: Page
    ) -> tuple[List[StepResult], List[str], str, str]:
        """
        执行用例步骤
        
        Returns:
            (step_results, screenshots, case_status, error_message)
        """
        step_results: List[StepResult] = []
        screenshots: List[str] = []
        case_status = "passed"
        error_message = ""
        
        for i, step_text in enumerate(natural_case.steps):
            logger.info(f"\n--- 步骤 {i+1}: {step_text} ---")
            
            step_start_time = datetime.now()
            step_success = False
            step_error = None
            action: Optional[Action] = None
            retry_count = 0
            rollback_count = 0
            
            # 智能重试机制
            while retry_count <= self.retry_count:
                try:
                    # 动态调整：每一步都重新提取DOM，确保使用最新状态
                    logger.info("📊 提取最新DOM状态")
                    dom_state = await self.dom_engine.process(page, strategy=DOMStrategy.INTERACTIVE)
                    
                    # 记录DOM对象（如果配置开启）
                    if self.enable_dom_recording and self.report_generator and self.dom_serializer:
                        await self._save_dom_snapshot(dom_state, natural_case.name, i+1, step_text)
                    
                    # 识别
                    action = await self.recognition_engine.recognize(step_text, dom_state)
                    logger.info(f"识别动作: {action.action_type} - {action.description} (置信度: {action.confidence:.2f})")
                    
                    # 打印Action对象详情（用于调试）
                    self._log_action_details(action)
                    
                    # 记录步骤历史（用于回退）
                    self._record_step(step_text, action, page)
                    step_index = len(self.step_history) - 1
                    
                    # 动态调整：根据动作置信度决定是否执行
                    if action.confidence < 0.5:
                        logger.warning(f"⚠️ 动作置信度较低 ({action.confidence:.2f})，尝试重新识别")
                        # 尝试使用LLM策略重新识别
                        action = await self.recognition_engine.recognize(
                            step_text, 
                            dom_state,
                            strategy="llm_semantic"
                        )
                        logger.info(f"🔄 重新识别动作: {action.action_type} - {action.description} (置信度: {action.confidence:.2f})")
                    
                    # 对于输入操作，记录输入前的值
                    if action.action_type == ActionType.INPUT and action.locators and action.locators[0].type in ["css", "xpath"]:
                        try:
                            resolved_locator = self._resolve_locator(action.locators[0], dom_state)
                            if resolved_locator:
                                element = page.locator(resolved_locator).first
                                if await element.count() > 0:
                                    before_value = await element.input_value()
                                    self._update_step_record(step_index, input_before_value=before_value)
                        except Exception as e:
                            logger.debug(f"记录输入前值失败: {e}")
                    
                    # 执行
                    step_success = await self.execute(action, page, dom_state)
                    if step_success:
                        logger.info("✅ 步骤执行成功")
                        # 动态调整：执行成功后，我们可以根据需要更新上下文或进行其他调整
                        logger.info("🔄 执行成功，准备下一步")
                        break
                    else:
                        retry_count += 1
                        if retry_count <= self.retry_count:
                            logger.warning(f"⚠️ 步骤执行失败，重试 {retry_count}/{self.retry_count}")
                            
                            # 智能回退机制：如果多次失败，尝试回退
                            if retry_count >= 2 and rollback_count < 2:
                                logger.info("🔄 尝试智能回退")
                                rollback_success = await self._smart_rollback(page, rollback_count + 1)
                                if rollback_success:
                                    rollback_count += 1
                                    retry_count = 0  # 重置重试计数
                                    logger.info("✅ 智能回退成功")
                                else:
                                    logger.warning("❌ 智能回退失败，继续重试")
                            
                            # 重试前等待（动态计算）
                            retry_wait = self._calculate_dynamic_wait_time(action.action_type, False)
                            logger.debug(f"⏱️  重试等待: {retry_wait}秒")
                            await page.wait_for_timeout(int(retry_wait * 1000))
                        else:
                            logger.error(f"❌ 步骤执行失败: {step_text} (已重试 {self.retry_count}次)")
                            step_error = f"Step execution failed after {self.retry_count} retries: {step_text}"
                
                except Exception as e:
                    retry_count += 1
                    if retry_count <= self.retry_count:
                        logger.warning(f"⚠️ 步骤执行异常，重试 {retry_count}/{self.retry_count}: {e}")
                        
                        # 智能回退机制：如果多次失败，尝试回退
                        if retry_count >= 2 and rollback_count < 2:
                            logger.info("🔄 尝试智能回退")
                            rollback_success = await self._smart_rollback(page, rollback_count + 1)
                            if rollback_success:
                                rollback_count += 1
                                retry_count = 0  # 重置重试计数
                                logger.info("✅ 智能回退成功")
                            else:
                                logger.warning("❌ 智能回退失败，继续重试")
                        
                        # 重试前等待
                        action_type = action.action_type if action else ActionType.UNKNOWN
                        retry_wait = self._calculate_dynamic_wait_time(action_type, False)
                        logger.debug(f"⏱️  异常重试等待: {retry_wait}秒")
                        await page.wait_for_timeout(int(retry_wait * 1000))
                    else:
                        logger.error(f"❌ 步骤执行异常: {e}", exc_info=True)
                        step_success = False
                        step_error = str(e)
                        break
            
            # 更新用例状态
            if not step_success:
                if not natural_case.failure_continue:
                    case_status = "failed"
                    error_message = step_error
                    break
            
            # 捕获截图
            screenshot_b64 = await self._capture_screenshot(page, i+1)
            if screenshot_b64:
                screenshots.append(screenshot_b64)
            
            # 创建步骤结果
            step_result = self._create_step_result(
                step_number=i+1,
                action=action,
                step_success=step_success,
                step_error=step_error,
                step_start_time=step_start_time
            )
            step_results.append(step_result)
            
            # 动态调整：计算并应用等待时间
            if action:
                wait_time = self._calculate_dynamic_wait_time(action.action_type, step_success)
                logger.debug(f"⏱️  动态等待: {wait_time}秒")
                
                # 执行等待
                await page.wait_for_timeout(int(wait_time * 1000))
                
                # 更新执行历史
                self._record_execution_history(action.action_type, step_success, wait_time)
                
                # 更新学习到的等待时间
                self._update_wait_time_learning(action.action_type, wait_time, step_success)
        
        return step_results, screenshots, case_status, error_message
    
    async def _execute_assertions(
        self,
        natural_case: NaturalLanguageCase,
        page: Page,
        step_count: int = 0
    ) -> tuple[bool, List[StepResult], List[str]]:
        """
        执行断言
        
        Args:
            natural_case: 自然语言用例
            page: Playwright Page对象
            step_count: 已有步骤数量（用于断言步骤编号）
        
        Returns:
            (has_failure, assertion_results, assertion_screenshots)
        """
        has_failure = False
        assertion_results: List[StepResult] = []
        assertion_screenshots: List[str] = []
        
        for i, assert_text in enumerate(natural_case.assertions):
            logger.info(f"\n--- 断言 {i+1}: {assert_text} ---")
            
            assertion_start_time = datetime.now()
            assertion_success = False
            assertion_error = None
            action: Optional[Action] = None
            
            try:
                # 【新增】1. 等待网络加载完成（确保DOM是最新的）
                await self._wait_for_network_idle(page, ActionType.ASSERT)
                
                # 2. 断言使用all_visible策略（需要所有可见元素）
                dom_state = await self.dom_engine.process(page, strategy=DOMStrategy.ALL_VISIBLE)
                
                # 【新增】3. 记录DOM对象（如果配置开启）
                assertion_step_number = step_count + i + 1
                if self.enable_dom_recording and self.report_generator and self.dom_serializer:
                    await self._save_dom_snapshot(
                        dom_state, 
                        natural_case.name, 
                        assertion_step_number, 
                        f"断言: {assert_text}"
                    )
                
                # 4. 识别
                action = await self.recognition_engine.recognize(assert_text, dom_state)
                
                # 5. 执行断言验证
                if action.action_type == ActionType.ASSERT:
                    assertion_success = await self.assertion_engine.verify(action, page, dom_state)
                else:
                    # 如果识别引擎没有识别为断言，尝试作为断言处理
                    logger.warning(f"识别类型非断言 ({action.action_type})，尝试作为断言执行")
                    action = Action(
                        action_type=ActionType.ASSERT,
                        description=assert_text,
                        value=assert_text,
                        confidence=1.0,
                        locators=[]
                    )
                    assertion_success = await self.assertion_engine.verify(action, page, dom_state)
                
                if not assertion_success:
                    logger.error(f"❌ 断言失败: {assert_text}")
                    assertion_error = f"Assertion failed: {assert_text}"
                    has_failure = True
                    if not natural_case.failure_continue:
                        break
                else:
                    logger.info("✅ 断言通过")
            
            except Exception as e:
                logger.error(f"断言执行异常: {e}", exc_info=True)
                assertion_success = False
                assertion_error = str(e)
                has_failure = True
                if not natural_case.failure_continue:
                    break
            
            # 【新增】6. 捕获截图
            screenshot_b64 = await self._capture_screenshot(page, assertion_step_number)
            if screenshot_b64:
                assertion_screenshots.append(screenshot_b64)
            
            # 【新增】7. 创建断言结果（作为步骤结果）
            assertion_result = self._create_step_result(
                step_number=assertion_step_number,
                action=action,
                step_success=assertion_success,
                step_error=assertion_error,
                step_start_time=assertion_start_time,
                is_assertion=True,
                assertion_text=assert_text
            )
            assertion_results.append(assertion_result)
            
            await asyncio.sleep(0.5)  # 断言间短暂等待
        
        return has_failure, assertion_results, assertion_screenshots
    
    async def _save_dom_snapshot(
        self,
        dom_state: DOMState,
        case_name: str,
        step_number: int,
        step_text: str
    ):
        """保存DOM快照"""
        if not self.report_generator or not self.report_generator.doms_dir or not self.dom_serializer:
            return
        
        try:
            self.dom_serializer.save_dom_snapshot(
                dom_state=dom_state,
                case_name=case_name,
                step_number=step_number,
                step_text=step_text,
                output_dir=self.report_generator.doms_dir
            )
        except Exception as e:
            logger.warning(f"保存DOM快照失败: {e}")
    
    async def _capture_screenshot(self, page: Page, step_number: int) -> Optional[str]:
        """捕获截图"""
        if not self.enable_screenshots:
            return None
        
        try:
            screenshot_bytes = await page.screenshot(type='png')
            screenshot_b64 = base64.b64encode(screenshot_bytes).decode('utf-8')
            logger.debug(f"✅ 步骤 {step_number} 截图已捕获")
            return screenshot_b64
        except Exception as e:
            logger.warning(f"捕获截图失败: {e}")
            return None
    
    def _create_step_result(
        self,
        step_number: int,
        action: Optional[Action],
        step_success: bool,
        step_error: Optional[str],
        step_start_time: datetime,
        is_assertion: bool = False,
        assertion_text: Optional[str] = None
    ) -> StepResult:
        """创建步骤结果对象"""
        step_duration = (datetime.now() - step_start_time).total_seconds()
        
        # 如果是断言，使用断言文本作为element_name（描述）
        element_name = assertion_text if is_assertion and assertion_text else (action.element_description if action else None)
        action_type_str = str(action.action_type) if action else (str(ActionType.ASSERT) if is_assertion else "unknown")
        
        return StepResult(
            step_number=step_number,
            action=action_type_str,
            element_name=element_name,
            value=action.value if action else None,
            status=ExecutionStatus.PASSED if step_success else ExecutionStatus.FAILED,
            error_message=step_error,
            duration=step_duration,
            timestamp=step_start_time
        )
    
    def _record_execution_history(self, action_type: ActionType, success: bool, wait_time: float):
        """
        记录执行历史
        
        Args:
            action_type: 动作类型
            success: 执行是否成功
            wait_time: 使用的等待时间
        """
        history_item = {
            "action_type": action_type,
            "success": success,
            "wait_time": wait_time,
            "timestamp": datetime.now()
        }
        self.execution_history.append(history_item)
        
        # 限制历史记录长度
        if len(self.execution_history) > 100:
            self.execution_history = self.execution_history[-100:]
    
    def _calculate_dynamic_wait_time(self, action_type: ActionType, step_success: bool) -> float:
        """
        计算动态等待时间
        
        基于以下因素：
        1. 动作类型的基础等待时间
        2. 最近执行历史（成功率、等待时间）
        3. 执行结果（成功/失败）
        4. 学习到的最佳等待时间
        
        Args:
            action_type: 动作类型
            step_success: 步骤执行是否成功
            
        Returns:
            计算得到的等待时间（秒）
        """
        # 1. 获取基础等待时间
        base_wait = self.base_wait_times.get(action_type, self.default_wait_time)
        
        # 2. 基于最近历史调整（最近10次执行）
        recent_history = [h for h in self.execution_history if h["action_type"] == action_type][-10:]
        if recent_history:
            # 计算成功率
            success_rate = sum(1 for h in recent_history if h["success"]) / len(recent_history)
            
            # 计算平均等待时间
            avg_wait = sum(h["wait_time"] for h in recent_history) / len(recent_history)
            
            # 基于成功率调整
            if success_rate < 0.6:
                # 成功率低，增加等待时间
                base_wait *= 1.5
            elif success_rate > 0.9:
                # 成功率高，减少等待时间
                base_wait *= 0.8
            
            # 结合平均等待时间
            base_wait = (base_wait + avg_wait) / 2
        
        # 3. 基于当前执行结果调整
        if not step_success:
            # 执行失败，增加等待时间
            base_wait *= 2.0
        
        # 4. 应用学习到的最佳等待时间
        if action_type in self.wait_time_learnings:
            learned_wait = self.wait_time_learnings[action_type]
            base_wait = (base_wait + learned_wait) / 2
        
        # 5. 限制在合理范围内
        wait_time = max(self.min_wait_time, min(self.max_wait_time, base_wait))
        
        return round(wait_time, 2)
    
    def _update_wait_time_learning(self, action_type: ActionType, wait_time: float, success: bool):
        """
        更新等待时间学习
        
        Args:
            action_type: 动作类型
            wait_time: 使用的等待时间
            success: 执行是否成功
        """
        if action_type not in self.wait_time_learnings:
            self.wait_time_learnings[action_type] = wait_time
            return
        
        current_learning = self.wait_time_learnings[action_type]
        
        # 根据执行结果调整学习到的等待时间
        if success:
            # 执行成功，微调等待时间（偏向减少）
            self.wait_time_learnings[action_type] = (current_learning * 0.7 + wait_time * 0.3)
        else:
            # 执行失败，增加等待时间
            self.wait_time_learnings[action_type] = (current_learning * 0.5 + wait_time * 1.5)
    
    def _record_step(self, step_text: str, action: Action, page: Page):
        """
        记录步骤执行前的状态，用于回退
        
        Args:
            step_text: 步骤文本
            action: 识别出的动作
            page: Playwright Page对象
        """
        # 记录页面URL
        url = page.url
        
        # 构建步骤记录
        step_record = {
            "step_text": step_text,
            "action": action,
            "url": url,
            "timestamp": datetime.now()
        }
        
        # 为不同动作类型记录额外的回退信息
        if action.action_type == ActionType.INPUT:
            # 记录输入前的值
            if action.locators and action.locators[0].type in ["css", "xpath"]:
                step_record["input_before_value"] = None  # 将在执行后补充
        
        self.step_history.append(step_record)
        
        # 限制历史记录长度
        if len(self.step_history) > self.max_rollback_steps:
            self.step_history = self.step_history[-self.max_rollback_steps:]
    
    def _update_step_record(self, step_index: int, **kwargs):
        """
        更新步骤记录，添加执行后的信息
        
        Args:
            step_index: 步骤索引
            **kwargs: 要更新的键值对
        """
        if step_index >= 0 and step_index < len(self.step_history):
            self.step_history[step_index].update(kwargs)
    
    async def _rollback_navigate(self, page: Page, step_record: dict):
        """
        回退导航操作
        
        Args:
            page: Playwright Page对象
            step_record: 步骤记录
        """
        logger.info(f"🔄 回退导航操作: {step_record['url']}")
        await page.go_back()
        await self._wait_for_network_idle(page, ActionType.GO_BACK)
        return True
    
    async def _rollback_click(self, page: Page, step_record: dict):
        """
        回退点击操作
        
        Args:
            page: Playwright Page对象
            step_record: 步骤记录
        """
        logger.info(f"🔄 回退点击操作: {step_record['action'].description}")
        # 对于点击操作，尝试回退到之前的URL
        if 'url' in step_record:
            await page.goto(step_record['url'])
            await self._wait_for_network_idle(page, ActionType.NAVIGATE)
        return True
    
    async def _rollback_input(self, page: Page, step_record: dict):
        """
        回退输入操作
        
        Args:
            page: Playwright Page对象
            step_record: 步骤记录
        """
        logger.info(f"🔄 回退输入操作: {step_record['action'].description}")
        
        # 如果有输入前的值，恢复它
        if 'input_before_value' in step_record and step_record['action'].locators:
            action = step_record['action']
            for locator in action.locators:
                try:
                    resolved_locator = self._resolve_locator(locator, None)
                    if resolved_locator:
                        element = page.locator(resolved_locator).first
                        await element.fill(step_record['input_before_value'])
                        await page.wait_for_timeout(300)
                        return True
                except Exception as e:
                    logger.debug(f"回退输入失败: {e}")
        return False
    
    async def _rollback_select(self, page: Page, step_record: dict):
        """
        回退选择操作
        
        Args:
            page: Playwright Page对象
            step_record: 步骤记录
        """
        logger.info(f"🔄 回退选择操作: {step_record['action'].description}")
        # 选择操作的回退比较复杂，尝试重新加载页面
        if 'url' in step_record:
            await page.goto(step_record['url'])
            await self._wait_for_network_idle(page, ActionType.NAVIGATE)
        return True
    
    async def _rollback_hover(self, page: Page, step_record: dict):
        """
        回退悬停操作
        
        Args:
            page: Playwright Page对象
            step_record: 步骤记录
        """
        logger.info(f"🔄 回退悬停操作")
        # 悬停操作通常不需要回退，因为它不会改变页面状态
        return True
    
    async def _rollback_scroll(self, page: Page, step_record: dict):
        """
        回退滚动操作
        
        Args:
            page: Playwright Page对象
            step_record: 步骤记录
        """
        logger.info(f"🔄 回退滚动操作")
        # 滚动到顶部
        await page.evaluate("window.scrollTo(0, 0)")
        await page.wait_for_timeout(300)
        return True
    
    async def _rollback_step(self, step_record: dict, page: Page) -> bool:
        """
        回退单个步骤
        
        Args:
            step_record: 要回退的步骤记录
            page: Playwright Page对象
        
        Returns:
            是否成功回退
        """
        action_type = step_record["action"].action_type
        
        # 查找对应的回退策略
        if action_type in self.rollback_strategies:
            return await self.rollback_strategies[action_type](page, step_record)
        
        # 默认回退策略：重新加载页面
        logger.info(f"🔄 使用默认回退策略")
        if 'url' in step_record:
            await page.goto(step_record['url'])
            await self._wait_for_network_idle(page, ActionType.NAVIGATE)
            return True
        
        return False
    
    async def _smart_rollback(self, page: Page, rollback_count: int = 1) -> bool:
        """
        智能回退机制
        
        Args:
            page: Playwright Page对象
            rollback_count: 要回退的步数
        
        Returns:
            是否成功回退
        """
        if rollback_count <= 0 or not self.step_history:
            return False
        
        # 确定要回退的步数
        actual_rollback = min(rollback_count, len(self.step_history))
        logger.info(f"🔄 开始智能回退，回退 {actual_rollback} 步")
        
        success = True
        for i in range(actual_rollback):
            # 获取最前面的步骤记录（因为列表是按顺序存储的：[step1, step2, step3]）
            step_record = self.step_history.pop(0)
            
            # 执行回退
            if not await self._rollback_step(step_record, page):
                success = False
                logger.warning(f"❌ 回退步骤 {step_record['step_text']} 失败")
            else:
                logger.info(f"✅ 回退步骤 {step_record['step_text']} 成功")
        
        return success
    
    def _log_action_details(self, action: Action):
        """打印Action对象详情（用于调试）"""
        action_dict = {
            "action_type": str(action.action_type),
            "description": action.description,
            "value": action.value,
            "confidence": action.confidence,
            "locators": [
                {
                    "type": loc.type,
                    "value": loc.value,
                    "confidence": loc.confidence,
                    "metadata": loc.metadata
                }
                for loc in action.locators
            ],
            "metadata": action.metadata,
            "element_description": action.element_description,
            "assertion_type": action.assertion_type,
            "expected_value": action.expected_value
        }
        logger.info(f"📋 Action对象详情 (JSON):")
        logger.info(json.dumps(action_dict, indent=2, ensure_ascii=False))
    
    async def _build_and_save_test_result(
        self,
        natural_case: NaturalLanguageCase,
        step_results: List[StepResult],
        screenshots: List[str],
        case_status: str,
        error_message: str
    ) -> Optional[TestResult]:
        """构建并保存测试结果"""
        if not self.report_generator:
            return None
        
        try:
            test_result = TestResult(
                test_case_name=natural_case.name,
                status=ExecutionStatus.PASSED if case_status == "passed" else ExecutionStatus.FAILED,
                start_time=datetime.now(),
                end_time=datetime.now(),
                steps=step_results,
                error_message=error_message if error_message else None
            )
            
            # 保存用例数据（包含截图）
            json_report_path = await self.report_generator.save_case_data(
                test_result=test_result,
                natural_case=natural_case,
                browser_screenshots=screenshots
            )
            
            # 更新test_result的json_report_path
            test_result.json_report_path = json_report_path
            logger.debug(f"✅ 用例数据已保存")
            
            return test_result
            
        except Exception as e:
            logger.warning(f"保存用例数据失败: {e}")
            return None

    def _get_handler(self, action_type: ActionType):
        """获取操作处理函数"""
        handlers = {
            ActionType.NAVIGATE: self._handle_navigate,
            ActionType.CLICK: self._handle_click,
            ActionType.INPUT: self._handle_input,
            ActionType.SELECT: self._handle_select,
            ActionType.WAIT: self._handle_wait,
            ActionType.SCROLL_INTO_VIEW: self._handle_scroll,
            ActionType.SCROLL_PAGE: self._handle_scroll,
            ActionType.HOVER: self._handle_hover,
            ActionType.GO_BACK: self._handle_go_back,
            ActionType.SCREENSHOT: self._handle_screenshot,
        }
        return handlers.get(action_type)
    
    async def _handle_navigate(self, action: Action, page: Page, locator: str) -> bool:
        """处理导航操作"""
        url = action.value
        if not url:
            logger.error("导航动作缺少 URL")
            return False
        
        try:
            await page.goto(url, wait_until="networkidle", timeout=60000)
            return True
        except Exception as e:
            logger.warning(f"networkidle超时，降级到load: {e}")
            try:
                await page.goto(url, wait_until="load", timeout=30000)
                return True
            except Exception as e2:
                logger.error(f"导航失败: {e2}")
                return False
    
    async def _handle_click(self, action: Action, page: Page, locator: str) -> bool:
        """处理点击操作"""
        try:
            element = page.locator(locator).first
            count = await element.count()
            if count == 0:
                return False
            
            if not await element.is_visible():
                # 尝试滚动到元素
                await element.scroll_into_view_if_needed()
            
            await element.click(timeout=5000)
            await asyncio.sleep(0.5)  # 等待页面响应
            return True
        except Exception as e:
            logger.warning(f"点击失败: {e}")
            return False

    async def _handle_input(self, action: Action, page: Page, locator: str) -> bool:
        """处理输入操作"""
        try:
            element = page.locator(locator).first
            count = await element.count()
            if count == 0:
                return False
            
            if not await element.is_visible():
                await element.scroll_into_view_if_needed()
            
            # 清空并输入
            await element.clear()
            await element.fill(str(action.value), timeout=5000)
            return True
        except Exception as e:
            logger.warning(f"输入失败: {e}")
            return False

    async def _handle_select(self, action: Action, page: Page, locator: str) -> bool:
        """处理选择操作（下拉框）"""
        try:
            element = page.locator(locator).first
            count = await element.count()
            if count == 0:
                return False
            
            # 先点击下拉框
            await element.click()
            await asyncio.sleep(0.5)  # 增加等待时间，确保下拉菜单出现
            
            # 尝试选择选项（通用方法）
            # 方法1：如果是原生select，直接使用select_option
            try:
                await element.select_option(str(action.value), timeout=2000)
                return True
            except:
                pass
            
            # 方法2：查找包含目标文本的选项并点击（通用方法）
            # 从action中提取选项文本（可能是element_description或value）
            option_text = None
            if action.value:
                option_text = str(action.value)
            elif action.element_description:
                # 从描述中提取选项文本（如"选择按播放量排序" -> "按播放量排序"）
                desc = action.element_description
                if "选择" in desc:
                    option_text = desc.replace("选择", "").strip()
                else:
                    option_text = desc
            
            if not option_text:
                logger.warning("无法提取选项文本")
                return False
            
            # 等待下拉菜单出现（使用Playwright的等待机制）
            try:
                # 等待下拉菜单出现（通用选择器）
                await page.wait_for_selector(
                    '.el-select-dropdown, .ant-select-dropdown, [class*="dropdown"], [class*="menu"], ul[class*="list"], div[role="listbox"], div[role="menu"]',
                    state='visible',
                    timeout=3000
                )
            except:
                # 如果等待失败，继续尝试
                pass
            
            # 使用JavaScript查找并点击（通用方法，不针对特定框架）
            # 注意：locator可能是XPath，需要特殊处理
            params = {
                'locator': locator,
                'locatorType': 'css',  # 默认CSS，如果是XPath会在JavaScript中处理
                'optionText': option_text
            }
            
            # 检查locator类型
            if locator.startswith('xpath=') or locator.startswith('/'):
                params['locatorType'] = 'xpath'
                # 移除xpath=前缀
                if locator.startswith('xpath='):
                    params['locator'] = locator[6:]
            
            success = await page.evaluate("""
                (params) => {
                    // 查找触发元素
                    let trigger = null;
                    if (params.locatorType === 'xpath') {
                        // XPath定位（使用document.evaluate）
                        const xpathResult = document.evaluate(
                            params.locator,
                            document,
                            null,
                            XPathResult.FIRST_ORDERED_NODE_TYPE,
                            null
                        );
                        trigger = xpathResult.singleNodeValue;
                    } else {
                        // CSS选择器
                        trigger = document.querySelector(params.locator);
                    }
                    if (!trigger) return false;
                    
                    // 查找下拉菜单（通用方法：查找所有可能的下拉菜单容器）
                    let dropdown = null;
                    
                    // 方法1：查找最近的包含下拉菜单的容器
                    const parent = trigger.closest('.el-select, .ant-select, [class*="select"], [class*="dropdown"]');
                    if (parent) {
                        dropdown = parent.querySelector('.el-select-dropdown, .ant-select-dropdown, [class*="dropdown"], [class*="menu"]');
                    }
                    
                    // 方法2：查找页面中所有可见的下拉菜单
                    if (!dropdown) {
                        const allDropdowns = document.querySelectorAll('.el-select-dropdown, .ant-select-dropdown, [class*="dropdown"], [class*="menu"]');
                        for (const dd of allDropdowns) {
                            const style = window.getComputedStyle(dd);
                            if (style.display !== 'none' && style.visibility !== 'hidden') {
                                dropdown = dd;
                                break;
                            }
                        }
                    }
                    
                    // 方法3：查找所有包含选项的元素（更通用）
                    if (!dropdown) {
                        // 查找所有可能包含选项的容器
                        const possibleContainers = document.querySelectorAll('ul, ol, div[role="listbox"], div[role="menu"]');
                        for (const container of possibleContainers) {
                            const style = window.getComputedStyle(container);
                            if (style.display !== 'none' && style.visibility !== 'hidden') {
                                const options = container.querySelectorAll('li, [role="option"], [role="menuitem"]');
                                if (options.length > 0) {
                                    dropdown = container;
                                    break;
                                }
                            }
                        }
                    }
                    
                    if (dropdown) {
                        // 查找所有选项（通用选择器）
                        const options = dropdown.querySelectorAll('li, [role="option"], [role="menuitem"], .el-select-dropdown__item, .ant-select-item-option, [class*="option"], [class*="item"]');
                        for (const opt of options) {
                            const text = (opt.textContent || opt.innerText || '').trim();
                            if (text.includes(params.optionText) || params.optionText.includes(text)) {
                                opt.click();
                                return true;
                            }
                        }
                    }
                    return false;
                }
            """, params)
            
            if success:
                await asyncio.sleep(0.3)
                return True
            
            # 方法3：降级到文本定位器
            option_locator = page.locator(f'text={option_text}').first
            if await option_locator.count() > 0:
                await option_locator.click()
                await asyncio.sleep(0.3)
                return True
            
            return False
        except Exception as e:
            logger.warning(f"选择失败: {e}")
            return False
    
    async def _handle_wait(self, action: Action, page: Page, locator: str) -> bool:
        """处理等待操作"""
        seconds = 1
        if action.value:
            try:
                seconds = float(action.value)
            except:
                pass
        await asyncio.sleep(seconds)
        return True

    async def _handle_scroll(self, action: Action, page: Page, locator: str) -> bool:
        """处理滚动操作"""
        try:
            if locator:
                element = page.locator(locator).first
                if await element.count() > 0:
                    await element.scroll_into_view_if_needed()
                else:
                    await page.evaluate("window.scrollBy(0, 500)")
            else:
                await page.evaluate("window.scrollBy(0, 500)")
            return True
        except Exception as e:
            logger.warning(f"滚动失败: {e}")
            return False
    
    async def _handle_hover(self, action: Action, page: Page, locator: str) -> bool:
        """处理悬停操作"""
        try:
            element = page.locator(locator).first
            if await element.count() > 0:
                await element.hover()
                return True
            return False
        except Exception as e:
            logger.warning(f"悬停失败: {e}")
            return False
    
    async def _handle_go_back(self, action: Action, page: Page, locator: str) -> bool:
        """处理返回操作"""
        try:
            await page.go_back()
            return True
        except Exception as e:
            logger.warning(f"返回失败: {e}")
            return False
    
    async def _handle_screenshot(self, action: Action, page: Page, locator: str) -> bool:
        """处理截图操作"""
        try:
            if locator:
                element = page.locator(locator).first
                if await element.count() > 0:
                    await element.screenshot()
                else:
                    await page.screenshot()
            else:
                await page.screenshot()
            return True
        except Exception as e:
            logger.warning(f"截图失败: {e}")
            return False
    
    def _resolve_locator(
        self,
        locator: Locator,
        dom_state: Optional[DOMState]
    ) -> Optional[str]:
        """
        解析定位器为Playwright可用的格式
        
        定位器优先级：
        1. data-test-id（最高优先级）
        2. CSS选择器（id、class等）
        3. XPath
        4. 元素索引
        5. 文本定位器
        """
        if locator.type == "css":
            # CSS选择器（包括data-test-id）
            return locator.value
        elif locator.type == "xpath":
            return f"xpath={locator.value}"
        elif locator.type == "index":
            # 从dom_state中获取元素索引对应的选择器
            if dom_state and locator.metadata.get("node_id"):
                node = dom_state.selector_map.get(locator.metadata["node_id"])
                if node:
                    # 优先使用data-test-id
                    if node.attributes.get('data-test-id'):
                        return f'[data-test-id="{node.attributes["data-test-id"]}"]'
                    # 降级到其他CSS选择器
                    if node.attributes.get('id'):
                        return f"#{node.attributes['id']}"
                    if node.attributes.get('class'):
                        classes = node.attributes['class'].split() if isinstance(node.attributes['class'], str) else node.attributes['class']
                        if classes:
                            return f".{classes[0]}"
            return None
        elif locator.type == "text":
            return f"text={locator.value}"
        return None
    
    async def _wait_for_network_idle(
        self,
        page: Page,
        action_type: ActionType,
        timeout: int = 10000
    ):
        """
        等待网络加载完成（动作执行后）
        
        使用多种策略确保网络请求完成：
        1. 等待网络空闲（networkidle）- 主要策略
        2. 降级到load状态（如果networkidle超时）
        3. 固定等待（作为兜底）
        
        Args:
            page: Playwright Page对象
            action_type: 动作类型（某些动作可能不需要等待，如WAIT、SCROLL）
            timeout: 超时时间（毫秒，默认10秒）
        """
        # 某些动作不需要等待网络（如等待、滚动、截图）
        skip_wait_actions = {ActionType.WAIT, ActionType.SCROLL_INTO_VIEW, ActionType.SCROLL_PAGE, ActionType.SCREENSHOT}
        if action_type in skip_wait_actions:
            return
        
        try:
            # 策略1：等待网络空闲（主要策略）
            try:
                await page.wait_for_load_state("networkidle", timeout=timeout)
                logger.debug(f"✅ 网络已空闲 (动作: {action_type})")
                return
            except Exception as e:
                logger.debug(f"networkidle等待超时 ({timeout}ms)，降级到load: {e}")
            
            # 策略2：降级到load状态（如果networkidle超时）
            try:
                await page.wait_for_load_state("load", timeout=5000)
                logger.debug(f"✅ 页面已加载 (动作: {action_type})")
                return
            except Exception as e:
                logger.debug(f"load等待也超时，使用固定等待: {e}")
            
            # 策略3：固定等待（作为兜底，确保DOM有足够时间更新）
            await asyncio.sleep(0.5)
            logger.debug(f"✅ 使用固定等待完成 (动作: {action_type})")
            
        except Exception as e:
            logger.warning(f"等待网络加载时出错: {e}，继续执行")
    
    async def _highlight_element(self, page: Page, locator: str, duration: int = 800):
        """
        高亮显示元素（执行操作前）
        
        Args:
            page: Playwright Page对象
            locator: 元素定位器
            duration: 高亮持续时间（毫秒）
        """
        if not self.highlight_elements:
            return
        
        try:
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
            locator_obj = page.locator(locator).first
            if await locator_obj.count() > 0:
                await locator_obj.evaluate(highlight_script, duration)
        except Exception as e:
            logger.debug(f"高亮元素失败: {e}")
