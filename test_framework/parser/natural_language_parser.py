"""
自然语言用例解析器
将完全自然语言用例转换为结构化用例（阶段一）
"""

import importlib
import json
import logging
import re
from typing import List, Optional
from pathlib import Path


def _load_pydantic():
    """延迟加载 pydantic，兼容 v1/v2，并避免静态分析报错"""
    try:
        return importlib.import_module("pydantic")
    except ImportError:
        return importlib.import_module("pydantic.v1")


_pydantic = _load_pydantic()
BaseModel = _pydantic.BaseModel  # type: ignore[attr-defined]
Field = _pydantic.Field  # type: ignore[attr-defined]


def _load_pandas():
    """延迟加载 pandas，仅在需要解析 Excel 时导入"""
    try:
        return importlib.import_module("pandas")
    except ImportError as exc:  # pragma: no cover - 提示用户安装
        raise ImportError(
            "pandas is required for Excel parsing. Install it with: pip install pandas openpyxl"
        ) from exc

from test_framework.llm.base import BaseLLM
from test_framework.llm.messages import SystemMessage, UserMessage

from test_framework.models.test_case import (
    NaturalLanguageCase,
    StructuredTestCase as ModelStructuredTestCase,
    TestStep,
    ActionType,
    Assertion,
    AssertionType,
)
from test_framework.parser.data_generator import DataGenerator
from test_framework.parser.variable_resolver import VariableResolver
from test_framework.parser.rule_engine import RuleEngine, MatchType

logger = logging.getLogger(__name__)


# Pydantic 模型用于 LLM 结构化输出
class StructuredStepOutput(BaseModel):
    """结构化步骤输出"""
    action: str = Field(description="操作类型: navigate, click, input, select, assert, wait, scroll, upload")
    element_name: Optional[str] = Field(default=None, description="元素名称（自然语言描述）")
    value: Optional[str] = Field(default=None, description="测试数据值")
    url: Optional[str] = Field(default=None, description="导航 URL（仅用于 navigate 操作）")
    assert_type: Optional[str] = Field(default=None, description="断言类型（仅用于 assert 操作）")
    expected: Optional[str] = Field(default=None, description="预期结果（用于 assert 操作）")
    timeout: Optional[int] = Field(default=None, description="超时时间（秒）")


class StructuredTestCaseOutput(BaseModel):
    """结构化用例输出"""
    name: str = Field(description="用例名称", alias="testCaseName")  # 支持 Qwen 返回的 testCaseName
    priority: str = Field(default="P1", description="用例优先级", alias="testPriority")
    description: str = Field(default="", description="用例描述", alias="testDescription")
    steps: List[StructuredStepOutput] = Field(description="测试步骤列表", alias="testSteps")
    assertions: List[dict] = Field(default_factory=list, description="断言列表", alias="testAssertions")
    
    class Config:
        populate_by_name = True  # 允许使用原始字段名或别名


class NaturalLanguageParser:
    """自然语言用例解析器 - 将自然语言转换为结构化用例"""
    
    def __init__(self, llm: Optional[BaseLLM] = None, data_generator: Optional[DataGenerator] = None):
        """
        初始化自然语言解析器
        
        Args:
            llm: LLM 模型，用于自然语言理解
            data_generator: 数据生成器，用于执行内置函数
        """
        self.llm = llm
        self.data_generator = data_generator or DataGenerator()
        self.variable_resolver = VariableResolver(self.data_generator)
        self.rule_engine = RuleEngine()  # 初始化规则引擎
    
    async def parse_to_structured(
        self, 
        natural_language_case: NaturalLanguageCase
    ) -> ModelStructuredTestCase:
        """
        使用 LLM 将自然语言转换为结构化用例
        
        Args:
            natural_language_case: 自然语言用例
            
        Returns:
            StructuredTestCase: 结构化用例
        """
        if not self.llm:
            raise ValueError("LLM is required for parsing natural language cases")
        
        # 1. 解析变量定义并生成实际值
        resolved_variables = await self.variable_resolver.resolve_variables(
            natural_language_case.variables
        )
        
        # 2. 构建提示词（包含已解析的变量）
        messages = self._build_parse_prompt(natural_language_case, resolved_variables)
        
        # 3. 调用 LLM 进行转换（使用结构化输出）
        logger.info(f"正在解析自然语言用例: {natural_language_case.name}")
        try:
            response = await self.llm.ainvoke(
                messages,
                output_format=StructuredTestCaseOutput
            )
            # 从响应中提取结构化数据
            if hasattr(response, 'completion'):
                structured_output = response.completion
            elif hasattr(response, 'content'):
                # 如果返回的是字符串，尝试解析 JSON
                try:
                    content = getattr(response, 'content', '')
                    if isinstance(content, str):
                        # 尝试提取 JSON
                        json_match = re.search(r'\{.*\}', content, re.DOTALL)
                        if json_match:
                            data = json.loads(json_match.group(0))
                            structured_output = StructuredTestCaseOutput(**data)
                        else:
                            raise ValueError("无法从响应中提取 JSON")
                    else:
                        raise ValueError("响应内容不是字符串")
                except Exception as e:
                    logger.warning(f"JSON 解析失败，使用备用解析: {e}")
                    structured_output = None
            else:
                structured_output = None
            
            if structured_output is None:
                raise ValueError("LLM 响应格式不正确")
            
        except Exception as e:
            logger.error(f"LLM 调用失败: {e}，使用备用解析方法")
            structured_output = None
        
        # 4. 解析响应，生成结构化用例
        if structured_output:
            structured_case = self._parse_structured_output(structured_output, natural_language_case)
        else:
            # 降级到简单解析
            structured_case = self._parse_llm_response_fallback(natural_language_case)
        
        # 5. 替换变量引用为实际值
        structured_case = self.variable_resolver.replace_variables_in_case(
            structured_case, 
            resolved_variables
        )
        
        # 6. 设置原始用例引用
        structured_case.source_case = natural_language_case
        
        logger.info(f"用例解析完成: {natural_language_case.name}")
        return structured_case
    
    def _build_parse_prompt(
        self, 
        case: NaturalLanguageCase,
        resolved_variables: dict
    ) -> List:
        """构建 LLM 解析提示词（返回消息列表）"""
        system_prompt = """将自然语言测试用例转为结构化JSON，仅包含必要字段。

支持action：navigate, click, input, select, assert, wait, scroll, upload

规则：
1. 步骤必须有element_name（除navigate/wait）
2. 从步骤文本提取element_name
3. 仅返回JSON

输出格式：
{"name": "用例名", "priority": "P1", "steps": [{"action": "操作", "element_name": "元素", "value": "值"}], "assertions": [{"expected": "预期", "type": "TEXT_CONTAINS"}]}"""
        
        user_prompt = f"""转换测试用例：

名称：{case.name}
优先级：{case.priority}
描述：{case.description or ""}

测试数据：
{self._format_variables(resolved_variables)}

步骤：
{chr(10).join(f"{i+1}. {step}" for i, step in enumerate(case.steps))}

断言：
{chr(10).join(f"- {assertion}" for assertion in case.assertions) if case.assertions else "无"}

返回JSON格式。"""
        
        return [
            SystemMessage(content=system_prompt),
            UserMessage(content=user_prompt)
        ]
    
    def _format_variables(self, variables: dict) -> str:
        """格式化变量显示"""
        return "\n".join(f"{k} = {v}" for k, v in variables.items())
    
    def _parse_structured_output(
        self,
        structured_output: StructuredTestCaseOutput,
        source_case: NaturalLanguageCase
    ) -> ModelStructuredTestCase:
        """解析结构化输出，生成结构化用例"""
        steps = []
        
        for i, step_output in enumerate(structured_output.steps):
            # 转换操作类型
            try:
                action = ActionType(step_output.action.lower())
            except ValueError:
                logger.warning(f"未知的操作类型: {step_output.action}，跳过")
                continue
            
            # 如果 LLM 没有返回 element_name 或 value，尝试使用备用方法从原始文本中解析
            element_name = step_output.element_name
            value = step_output.value
            
            if (element_name is None or value is None) and i < len(source_case.steps):
                logger.warning(f"LLM 未返回完整信息，使用备用方法解析步骤: {source_case.steps[i]}")
                fallback_step = self._parse_step_text(source_case.steps[i], i + 1)
                if fallback_step:
                    if element_name is None:
                        element_name = fallback_step.element_name
                    if value is None:
                        value = fallback_step.value
                    logger.info(f"备用解析结果: element_name={element_name}, value={value}")
            
            step = TestStep(
                action=action,
                element_name=element_name,
                value=value,
                url=step_output.url,
                assert_type=step_output.assert_type,
                expected=step_output.expected,
                timeout=step_output.timeout,
                failure_continue=source_case.failure_continue,
            )
            steps.append(step)
        
        # 解析断言（将 dict 转换为 Assertion 对象）
        assertions = []
        if structured_output.assertions:
            # LLM 返回的是 dict 列表，需要转换为 Assertion 对象
            for assertion_dict in structured_output.assertions:
                if isinstance(assertion_dict, dict):
                    # 尝试从 dict 提取断言文本
                    assertion_text = assertion_dict.get('expected') or assertion_dict.get('description') or str(assertion_dict)
                    assertion = self._parse_assertion(assertion_text)
                    if assertion:
                        assertions.append(assertion)
        
        # 如果 LLM 没有返回断言，使用原始用例的断言
        if not assertions and source_case.assertions:
            for assertion_text in source_case.assertions:
                assertion = self._parse_assertion(assertion_text)
                if assertion:
                    assertions.append(assertion)
        
        case_data = {
            "name": structured_output.name or source_case.name,
            "priority": structured_output.priority or source_case.priority,
            "description": structured_output.description or source_case.description,
            "variables": source_case.variables,
            "steps": steps,
            "assertions": assertions,
            "failure_continue": source_case.failure_continue,
            "source_case": source_case,
        }
        return ModelStructuredTestCase(**case_data)  # type: ignore[arg-type]
    
    def _parse_llm_response_fallback(
        self,
        source_case: NaturalLanguageCase
    ) -> ModelStructuredTestCase:
        """备用解析方法（当 LLM 结构化输出失败时使用）"""
        logger.warning("使用备用解析方法")
        steps = []
        for i, step_text in enumerate(source_case.steps):
            step = self._parse_step_text(step_text, i + 1)
            if step:
                steps.append(step)
        
        # 解析断言
        assertions = []
        for assertion_text in source_case.assertions:
            assertion = self._parse_assertion(assertion_text)
            if assertion:
                assertions.append(assertion)
        
        fallback_case = {
            "name": source_case.name,
            "priority": source_case.priority,
            "description": source_case.description,
            "variables": source_case.variables,
            "steps": steps,
            "assertions": assertions,
            "failure_continue": source_case.failure_continue,
            "source_case": source_case,
        }
        return ModelStructuredTestCase(**fallback_case)  # type: ignore[arg-type]
    
    def _calculate_confidence(self, match_type: str, has_element: bool, has_value: bool) -> float:
        """
        计算解析置信度
        
        Args:
            match_type: 匹配类型（"exact"=精确匹配, "partial"=部分匹配, "fuzzy"=模糊匹配, "fallback"=兜底）
            has_element: 是否有明确的元素名称
            has_value: 是否有明确的操作值
            
        Returns:
            float: 置信度分数 (0.0-1.0)
        """
        # 基础置信度
        base_confidence = {
            "exact": 0.9,
            "partial": 0.7,
            "fuzzy": 0.5,
            "fallback": 0.3
        }[match_type]
        
        # 元素名称加成（+0.1）
        element_bonus = 0.1 if has_element else 0.0
        
        # 操作值加成（+0.1）
        value_bonus = 0.1 if has_value else 0.0
        
        # 计算最终置信度，最大为1.0
        return min(base_confidence + element_bonus + value_bonus, 1.0)
    
    def _parse_step_text(self, step_text: str, step_number: int) -> Optional[TestStep]:
        """解析步骤文本（备用方法，当 LLM 解析失败时使用）"""
        step_text_lower = step_text.lower()
        
        # 导航操作
        if "访问" in step_text or "打开" in step_text or "navigate" in step_text_lower or "go to" in step_text_lower:
            url_match = re.search(r'https?://[^\s]+', step_text)
            if url_match:
                return TestStep(
                    action=ActionType.NAVIGATE,
                    url=url_match.group(0),
                    confidence=self._calculate_confidence("exact", has_element=False, has_value=True)
                )
        
        # 输入操作
        elif "输入" in step_text or "input" in step_text_lower or "fill" in step_text_lower:
            # 提取元素名称和值
            element_name = "输入框"
            value = ""
            
            # 格式1：XX输入YY（最常见，无空格）- "手机号输入18501314773"
            input_match = re.search(r'^([^\s输入]+)输入([^\s，。]+)$', step_text)
            if input_match:
                element_name = input_match.group(1).strip()
                value = input_match.group(2).strip()
                logger.debug(f"解析输入步骤（格式1）: element_name={element_name}, value={value}")
            else:
                # 格式2：在XX输入YY - "在用户名输入admin"
                in_match = re.search(r'在\s*([^输入]+)\s*输入[：:]*\s*(.+)', step_text)
                if in_match:
                    element_name = in_match.group(1).strip()
                    value = in_match.group(2).strip()
                    logger.debug(f"解析输入步骤（格式2）: element_name={element_name}, value={value}")
                else:
                    # 格式3：输入XX：YY - "输入用户名：admin"
                    colon_match = re.search(r'输入([^：:]+)[：:]\s*(.+)', step_text)
                    if colon_match:
                        element_name = colon_match.group(1).strip()
                        value = colon_match.group(2).strip()
                        logger.debug(f"解析输入步骤（格式3）: element_name={element_name}, value={value}")
                    else:
                        # 格式4：输入 XX（只有值，无元素名）
                        value_only_match = re.search(r'输入\s+([^\s]+)', step_text)
                        if value_only_match:
                            value = value_only_match.group(1).strip()
                            logger.debug(f"解析输入步骤（格式4）: element_name={element_name}, value={value}")
            
            # 根据匹配模式确定置信度
            match_type = "exact" if input_match or in_match or colon_match else "partial" if value_only_match else "fallback"
            has_element = bool(element_name and element_name != "输入框")
            has_value = bool(value)
            
            return TestStep(
                action=ActionType.INPUT,
                element_name=element_name,
                value=value,
                confidence=self._calculate_confidence(match_type, has_element, has_value)
            )
        
        # 点击操作
        elif "点击" in step_text or "click" in step_text_lower:
            # 提取元素名称
            element_match = re.search(r'点击([^按钮链接]+)(?:按钮|链接)?', step_text)
            element_name = element_match.group(1).strip() if element_match else "按钮"
            
            match_type = "exact" if element_match else "fallback"
            has_element = bool(element_name and element_name != "按钮")
            
            return TestStep(
                action=ActionType.CLICK,
                element_name=element_name,
                confidence=self._calculate_confidence(match_type, has_element, has_value=False)
            )
        
        # 选择操作
        elif "选择" in step_text or "select" in step_text_lower:
            element_match = re.search(r'选择([^下拉]+)(?:下拉)?', step_text)
            value_match = re.search(r'选择\s+([^\s]+)', step_text)
            
            element_name = element_match.group(1).strip() if element_match else "下拉框"
            value = value_match.group(1) if value_match else None
            
            match_type = "exact" if element_match and value_match else "partial" if element_match or value_match else "fallback"
            has_element = bool(element_name and element_name != "下拉框")
            has_value = bool(value)
            
            return TestStep(
                action=ActionType.SELECT,
                element_name=element_name,
                value=value,
                confidence=self._calculate_confidence(match_type, has_element, has_value)
            )
        
        # 搜索操作
        elif "搜索" in step_text or "search" in step_text_lower:
            # 提取搜索查询和引擎
            query_match = re.search(r'搜索\s+["\']?([^"\']+)["\']?', step_text)
            engine_match = re.search(r'(duckduckgo|google|bing)', step_text_lower)
            query = query_match.group(1) if query_match else None
            engine = engine_match.group(1) if engine_match else "duckduckgo"
            
            match_type = "exact" if query_match else "fallback"
            has_element = False
            has_value = bool(query)
            
            return TestStep(
                action=ActionType.SEARCH,
                query=query,
                engine=engine,
                confidence=self._calculate_confidence(match_type, has_element, has_value)
            )
        
        # 返回操作
        elif "返回" in step_text or "go back" in step_text_lower or "后退" in step_text:
            return TestStep(
                action=ActionType.GO_BACK,
                confidence=self._calculate_confidence("exact", has_element=False, has_value=False)
            )
        
        # 发送按键操作
        elif "按键" in step_text or "send keys" in step_text_lower or "按" in step_text:
            keys_match = re.search(r'(?:按键|按|send keys)[：:]\s*([^\s]+)', step_text)
            keys = keys_match.group(1) if keys_match else None
            
            match_type = "exact" if keys_match else "fallback"
            has_element = False
            has_value = bool(keys)
            
            return TestStep(
                action=ActionType.SEND_KEYS,
                keys=keys,
                confidence=self._calculate_confidence(match_type, has_element, has_value)
            )
        
        # 切换标签页
        elif "切换标签" in step_text or "switch tab" in step_text_lower:
            tab_id_match = re.search(r'标签[：:]\s*([a-z0-9]{4})', step_text, re.IGNORECASE)
            tab_id = tab_id_match.group(1) if tab_id_match else None
            
            match_type = "exact" if tab_id_match else "fallback"
            has_element = False
            has_value = bool(tab_id)
            
            return TestStep(
                action=ActionType.SWITCH,
                tab_id=tab_id,
                confidence=self._calculate_confidence(match_type, has_element, has_value)
            )
        
        # 关闭标签页
        elif "关闭标签" in step_text or "close tab" in step_text_lower:
            tab_id_match = re.search(r'标签[：:]\s*([a-z0-9]{4})', step_text, re.IGNORECASE)
            tab_id = tab_id_match.group(1) if tab_id_match else None
            
            match_type = "exact" if tab_id_match else "fallback"
            has_element = False
            has_value = bool(tab_id)
            
            return TestStep(
                action=ActionType.CLOSE,
                tab_id=tab_id,
                confidence=self._calculate_confidence(match_type, has_element, has_value)
            )
        
        # 提取数据
        elif "提取" in step_text or "extract" in step_text_lower:
            query_match = re.search(r'提取\s+["\']?([^"\']+)["\']?', step_text)
            query = query_match.group(1) if query_match else step_text
            
            match_type = "exact" if query_match else "fallback"
            has_element = False
            has_value = bool(query and query != step_text)
            
            return TestStep(
                action=ActionType.EXTRACT,
                query=query,
                confidence=self._calculate_confidence(match_type, has_element, has_value)
            )
        
        # 查找文本/滚动到文本
        elif "查找文本" in step_text or "find text" in step_text_lower or "滚动到" in step_text:
            text_match = re.search(r'(?:查找文本|滚动到|find text)[：:]\s*["\']?([^"\']+)["\']?', step_text)
            text = text_match.group(1) if text_match else None
            
            match_type = "exact" if text_match else "fallback"
            has_element = False
            has_value = bool(text)
            
            return TestStep(
                action=ActionType.FIND_TEXT,
                value=text,
                confidence=self._calculate_confidence(match_type, has_element, has_value)
            )
        
        # 下拉框选项
        elif "获取下拉选项" in step_text or "dropdown options" in step_text_lower:
            return TestStep(
                action=ActionType.DROPDOWN_OPTIONS,
                element_name="下拉框",
                confidence=self._calculate_confidence("exact", has_element=False, has_value=False)
            )
        
        # 截图
        elif "截图" in step_text or "screenshot" in step_text_lower:
            return TestStep(
                action=ActionType.SCREENSHOT,
                confidence=self._calculate_confidence("exact", has_element=False, has_value=False)
            )
        
        # 断言操作
        elif "断言" in step_text or "assert" in step_text_lower or "验证" in step_text or "检查" in step_text:
            return TestStep(
                action=ActionType.ASSERT,
                element_name=None,
                expected=step_text,
                confidence=self._calculate_confidence("partial", has_element=False, has_value=True)
            )
        
        return None
    
    async def parse_excel(self, file_path: str | Path) -> List[NaturalLanguageCase]:
        """
        解析 Excel 格式的自然语言用例
        
        支持的 Excel 格式：
        - 列名：用例名称、用例优先级、用例描述、测试数据、用例步骤、断言、失败是否继续
        - 或者：name, priority, description, variables, steps, assertions, failure_continue
        
        Args:
            file_path: Excel 文件路径
            
        Returns:
            List[NaturalLanguageCase]: 自然语言用例列表
        """
        pd = _load_pandas()
        
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"Excel file not found: {file_path}")
        
        try:
            # 读取 Excel 文件（支持多个工作表）
            excel_file = pd.ExcelFile(file_path)
            cases = []
            
            # 遍历所有工作表
            for sheet_name in excel_file.sheet_names:
                df = pd.read_excel(excel_file, sheet_name=sheet_name)
                
                # 标准化列名（支持中英文）
                column_mapping = {
                    '用例名称': 'name',
                    'name': 'name',
                    '用例优先级': 'priority',
                    '优先级': 'priority',
                    'priority': 'priority',
                    '用例描述': 'description',
                    '检查点': 'description',
                    'description': 'description',
                    '测试数据': 'variables',
                    '测试变量': 'variables',
                    'variables': 'variables',
                    '用例步骤': 'steps',
                    '测试步骤': 'steps',
                    'steps': 'steps',
                    '断言': 'assertions',
                    'assertions': 'assertions',
                    '失败是否继续': 'failure_continue',
                    'failure_continue': 'failure_continue',
                }
                
                # 重命名列
                df.columns = [column_mapping.get(col, col) for col in df.columns]
                
                # 处理每一行
                for _, row in df.iterrows():
                    try:
                        # 解析用例名称
                        name = str(row.get('name', '')).strip()
                        if not name or name == 'nan':
                            continue
                        
                        # 解析优先级
                        priority = str(row.get('priority', 'P1')).strip()
                        if priority == 'nan':
                            priority = 'P1'
                        
                        # 解析描述
                        description = str(row.get('description', '')).strip()
                        if description == 'nan':
                            description = ''
                        
                        # 解析测试数据（变量定义）
                        variables = {}
                        variables_str = str(row.get('variables', '')).strip()
                        if variables_str and variables_str != 'nan':
                            # 支持多种分隔符：逗号、换行符、分号
                            if '\n' in variables_str or '\r\n' in variables_str:
                                var_defs = variables_str.replace('\r\n', '\n').split('\n')
                            elif ';' in variables_str:
                                var_defs = variables_str.split(';')
                            else:
                                var_defs = variables_str.split(',')
                            
                            for var_def in var_defs:
                                var_def = var_def.strip()
                                if var_def and '=' in var_def:
                                    var_name, var_value = var_def.split('=', 1)
                                    var_name = var_name.strip()
                                    var_value = var_value.strip()
                                    variables[var_name] = var_value
                                    logger.debug(f"Excel变量定义: {var_name} = {var_value}")
                        
                        # 🔧 解析变量定义并生成实际值（在解析Excel时完成）
                        resolved_variables = {}
                        if variables:
                            try:
                                resolved_variables = await self.variable_resolver.resolve_variables(variables)
                                logger.debug(f"变量解析完成: {resolved_variables}")
                            except Exception as e:
                                logger.warning(f"变量解析失败: {e}，将在执行时重试")
                        
                        # 解析用例步骤
                        steps = []
                        steps_str = str(row.get('steps', '')).strip()
                        if steps_str and steps_str != 'nan':
                            # 支持换行符或分号分隔
                            if '\n' in steps_str:
                                steps = [s.strip() for s in steps_str.split('\n') if s.strip()]
                            elif ';' in steps_str:
                                steps = [s.strip() for s in steps_str.split(';') if s.strip()]
                            else:
                                steps = [steps_str]
                        
                        # 🔄 替换步骤中的变量引用（如 ${phone}）
                        if resolved_variables:
                            steps = [self.variable_resolver._replace_var_refs(step, resolved_variables) for step in steps]
                        
                        # 解析断言
                        assertions = []
                        assertions_str = str(row.get('assertions', '')).strip()
                        if assertions_str and assertions_str != 'nan':
                            # 支持换行符或分号分隔
                            if '\n' in assertions_str:
                                assertions = [a.strip() for a in assertions_str.split('\n') if a.strip()]
                            elif ';' in assertions_str:
                                assertions = [a.strip() for a in assertions_str.split(';') if a.strip()]
                            else:
                                assertions = [assertions_str]
                        
                        # 🔄 替换断言中的变量引用（如 ${phone}）
                        if resolved_variables:
                            assertions = [self.variable_resolver._replace_var_refs(assertion, resolved_variables) for assertion in assertions]
                        
                        # 解析失败是否继续
                        failure_continue = False
                        failure_continue_str = str(row.get('failure_continue', '否')).strip().lower()
                        if failure_continue_str in ['是', 'yes', 'true', '1']:
                            failure_continue = True
                        
                        # 创建自然语言用例（使用 from_dict，避免字段不匹配问题）
                        case = NaturalLanguageCase.from_dict(
                            {
                                "name": name,
                                "priority": priority,
                                "description": description,
                                "variables": variables,
                                "steps": steps,
                                "assertions": assertions,
                                "failure_continue": failure_continue,
                            }
                        )
                        cases.append(case)
                        
                    except Exception as e:
                        logger.warning(f"解析 Excel 行失败: {e}，跳过该行")
                        continue
            
            logger.info(f"从 Excel 文件解析出 {len(cases)} 个用例")
            return cases
            
        except Exception as e:
            logger.error(f"解析 Excel 文件失败: {e}")
            raise
    
    def _calculate_assertion_confidence(self, match_type: str, has_element: bool, has_expected: bool) -> float:
        """
        计算断言解析置信度
        
        Args:
            match_type: 匹配类型（"exact"=精确匹配, "partial"=部分匹配, "fuzzy"=模糊匹配, "fallback"=兜底）
            has_element: 是否有明确的元素名称
            has_expected: 是否有明确的预期值
            
        Returns:
            float: 置信度分数 (0.0-1.0)
        """
        # 基础置信度
        base_confidence = {
            "exact": 0.9,
            "partial": 0.7,
            "fuzzy": 0.5,
            "fallback": 0.3
        }[match_type]
        
        # 元素名称加成（+0.1）
        element_bonus = 0.1 if has_element else 0.0
        
        # 预期值加成（+0.1）
        expected_bonus = 0.1 if has_expected else 0.0
        
        # 计算最终置信度，最大为1.0
        return min(base_confidence + element_bonus + expected_bonus, 1.0)
    
    def _parse_assertion(self, assertion_text: str) -> Optional[Assertion]:
        """
        解析断言文本为 Assertion 对象
        
        支持的断言格式：
        - "无法登录" / "登录失败" -> 检查页面包含错误提示
        - "页面存在XXX" / "页面包含XXX" -> 检查页面包含指定文本
        - "URL包含XXX" / "URL不包含XXX" -> 检查URL
        - "标题为XXX" / "标题包含XXX" -> 检查页面标题
        
        Args:
            assertion_text: 断言文本
            
        Returns:
            Assertion 对象，如果无法解析则返回 None
        """
        if not assertion_text or not assertion_text.strip():
            return None
        
        assertion_text = assertion_text.strip()
        assertion_lower = assertion_text.lower()
        
        # 优先处理"页面存在"、"页面包含"等明确格式（即使包含"无法"等关键词）
        # 页面包含文本
        if "存在" in assertion_text or "包含" in assertion_text or "含有" in assertion_text:
            # 提取引号中的文本（支持英文引号和中文引号）
            # 尝试多种引号格式
            expected_text = None
            # 中文双引号 "" (U+201C, U+201D)
            cn_match = re.search(r'\u201c([^\u201d]+)\u201d', assertion_text)
            if cn_match:
                expected_text = cn_match.group(1)
            else:
                # 英文引号 "" 或 ''
                en_match = re.search(r'["\']([^"\']+)["\']', assertion_text)
                if en_match:
                    expected_text = en_match.group(1)
            
            if expected_text:
                return Assertion(
                    type=AssertionType.TEXT_CONTAINS,
                    element="页面",
                    expected=expected_text,
                    description=assertion_text,
                    confidence=self._calculate_assertion_confidence("exact", has_element=True, has_expected=True)
                )
            
            # 如果没有引号，尝试提取"存在XXX"或"包含XXX"中的XXX
            match = re.search(r'(?:存在|包含|含有)(.+?)(?:$|，|。)', assertion_text)
            if match:
                expected_text = match.group(1).strip()
                # 再次检查是否有中英文引号，并移除（使用Unicode字符）
                expected_text = expected_text.strip('"\'\u201c\u201d\u2018\u2019')
                return Assertion(
                    type=AssertionType.TEXT_CONTAINS,
                    element="页面",
                    expected=expected_text,
                    description=assertion_text,
                    confidence=self._calculate_assertion_confidence("partial", has_element=True, has_expected=True)
                )
        
        # 页面不包含文本
        if "不存在" in assertion_text or "不包含" in assertion_text or "没有" in assertion_text:
            # 提取引号中的文本
            expected_text = None
            # 中文双引号 (U+201C, U+201D)
            cn_match = re.search(r'\u201c([^\u201d]+)\u201d', assertion_text)
            if cn_match:
                expected_text = cn_match.group(1)
            else:
                # 英文引号
                en_match = re.search(r'["\']([^"\']+)["\']', assertion_text)
                if en_match:
                    expected_text = en_match.group(1)
            
            if expected_text:
                return Assertion(
                    type=AssertionType.TEXT_NOT_CONTAINS,
                    element="页面",
                    expected=expected_text,
                    description=assertion_text,
                    confidence=self._calculate_assertion_confidence("exact", has_element=True, has_expected=True)
                )
            
            # 如果没有匹配到引号，尝试提取文本并移除可能的引号
            match = re.search(r'(?:不存在|不包含|没有)(.+?)(?:$|，|。)', assertion_text)
            if match:
                expected_text = match.group(1).strip().strip('"\'\u201c\u201d\u2018\u2019')
                return Assertion(
                    type=AssertionType.TEXT_NOT_CONTAINS,
                    element="页面",
                    expected=expected_text,
                    description=assertion_text,
                    confidence=self._calculate_assertion_confidence("partial", has_element=True, has_expected=True)
                )
        
        # 负面断言：无法、失败、错误（提取具体的错误提示内容）
        # 注意：这个处理放在"页面存在"之后，避免误匹配"页面存在XXX无法XXX"的情况
        if any(keyword in assertion_text for keyword in ["无法", "不能", "失败", "错误提示", "无法登入"]):
            # 如果已经匹配了"页面存在"等模式，跳过负面断言处理
            if "存在" in assertion_text or "包含" in assertion_text:
                pass  # 已经处理过了，跳过
            else:
                # 提取冒号后的内容："提示：非注册用户无法登入创作者后台" -> "非注册用户无法登入创作者后台"
                match = re.search(r'[:：](.+)', assertion_text)
                if match:
                    content = match.group(1).strip()
                    # 提取中文关键词（2个字以上）
                    keywords = re.findall(r'[\u4e00-\u9fa5]{2,}', content)
                    # 取前3-5个关键词组成匹配模式
                    if keywords:
                        expected_pattern = '|'.join(keywords[:min(5, len(keywords))])
                    else:
                        expected_pattern = content
                else:
                    # 没有冒号，直接提取关键词
                    keywords = re.findall(r'[\u4e00-\u9fa5]{2,}', assertion_text)
                    expected_pattern = '|'.join(keywords[:min(5, len(keywords))]) if keywords else "错误|失败|无效|不正确|Invalid|Error|Fail"
                
                return Assertion(
                    type=AssertionType.TEXT_CONTAINS,
                    element="页面",
                    expected=expected_pattern,  # 使用提取的关键词
                    description=assertion_text,
                    confidence=self._calculate_assertion_confidence("partial", has_element=True, has_expected=True)
                )
        
        # URL 断言
        if "URL" in assertion_text.upper() or "网址" in assertion_text or "地址" in assertion_text:
            # 提取引号中的URL
            expected_url_part = None
            # 中文双引号 (U+201C, U+201D)
            cn_match = re.search(r'\u201c([^\u201d]+)\u201d', assertion_text)
            if cn_match:
                expected_url_part = cn_match.group(1)
            else:
                en_match = re.search(r'["\']([^"\']+)["\']', assertion_text)
                if en_match:
                    expected_url_part = en_match.group(1)
            
            if expected_url_part:
                if "不包含" in assertion_text or "没有" in assertion_text:
                    # URL不包含XXX
                    return Assertion(
                        type=AssertionType.TEXT_NOT_CONTAINS,
                        element="URL",
                        expected=expected_url_part,
                        description=assertion_text,
                        confidence=self._calculate_assertion_confidence("exact", has_element=True, has_expected=True)
                    )
                else:
                    # URL包含XXX
                    return Assertion(
                        type=AssertionType.TO_HAVE_URL,
                        element="页面",
                        expected=expected_url_part,
                        description=assertion_text,
                        confidence=self._calculate_assertion_confidence("exact", has_element=True, has_expected=True)
                    )
        
        # 标题断言
        if "标题" in assertion_text or "title" in assertion_lower:
            # 提取引号中的标题
            expected_title = None
            # 中文双引号 (U+201C, U+201D)
            cn_match = re.search(r'\u201c([^\u201d]+)\u201d', assertion_text)
            if cn_match:
                expected_title = cn_match.group(1)
            else:
                en_match = re.search(r'["\']([^"\']+)["\']', assertion_text)
                if en_match:
                    expected_title = en_match.group(1)
            
            if expected_title:
                return Assertion(
                    type=AssertionType.TO_HAVE_TITLE,
                    element="页面",
                    expected=expected_title,
                    description=assertion_text,
                    confidence=self._calculate_assertion_confidence("exact", has_element=True, has_expected=True)
                )
        
        # 元素可见性断言
        if "可见" in assertion_text or "显示" in assertion_text or "visible" in assertion_lower:
            element_match = re.search(r'["\']?([^"\']+)["\']?\s*(?:可见|显示)', assertion_text)
            if element_match:
                element_name = element_match.group(1).strip()
                return Assertion(
                    type=AssertionType.TO_BE_VISIBLE,
                    element=element_name,
                    description=assertion_text,
                    confidence=self._calculate_assertion_confidence("exact", has_element=True, has_expected=False)
                )
        
        # 默认：作为文本包含断言
        logger.warning(f"无法精确解析断言: {assertion_text}，将其作为文本包含断言")
        return Assertion(
            type=AssertionType.TEXT_CONTAINS,
            element="页面",
            expected=assertion_text,
            description=assertion_text,
            confidence=self._calculate_assertion_confidence("fallback", has_element=False, has_expected=True)
        )
    
    # ========================================
    # 新架构方法：步骤级动态解析
    # ========================================
    
    async def parse_single_step(
        self,
        natural_step: str,
        context: Optional[dict] = None
    ) -> TestStep:
        """
        解析单个自然语言步骤（新架构方法）
        
        这是新架构的核心方法之一：只解析单个步骤，而不是整个用例。
        这样可以保持步骤数量和结构与业务人员编写的自然语言用例一致。
        
        Args:
            natural_step: 单个自然语言步骤（如 "输入用户名 admin"）
            context: 上下文信息（如前面步骤的结果）
        
        Returns:
            TestStep: 结构化步骤
        """
        logger.debug(f"解析单个步骤: {natural_step}")
        
        # 1. 优先使用规则引擎进行匹配（快速且准确）
        try:
            rule_result = self.rule_engine.match(natural_step)
            if rule_result:
                logger.debug(f"  → 规则引擎匹配成功: {rule_result.action_type} - {rule_result.element_name}，置信度: {rule_result.confidence}")
                
                # 转换为TestStep对象
                action_type = ActionType(rule_result.action_type)
                
                return TestStep(
                    action=action_type,
                    element_name=rule_result.element_name,
                    value=rule_result.value,
                    confidence=rule_result.confidence
                )
        except Exception as e:
            logger.debug(f"  → 规则引擎匹配失败: {e}")
        
        # 2. 回退到传统的基于规则的解析
        try:
            parsed_step = self._parse_step_text(natural_step, step_number=1)
            if parsed_step:
                logger.debug(f"  → 传统规则解析成功: {parsed_step.action} - {parsed_step.element_name}")
                return parsed_step
        except Exception as e:
            logger.debug(f"  → 传统规则解析失败: {e}")
        
        # 3. 如果规则解析失败且有LLM，使用LLM解析
        if self.llm:
            try:
                llm_step = await self._parse_single_step_with_llm(natural_step, context)
                if llm_step:
                    logger.debug(f"  → LLM解析成功: {llm_step.action} - {llm_step.element_name}")
                    return llm_step
            except Exception as e:
                logger.warning(f"  → LLM解析失败: {e}")
        
        # 4. 兜底：返回一个基本的步骤
        logger.warning(f"无法解析步骤，使用默认解析: {natural_step}")
        return TestStep(
            action=ActionType.CLICK,
            element_name=natural_step,
            confidence=0.3  # 兜底置信度
        )
    
    async def _parse_single_step_with_llm(
        self,
        natural_step: str,
        context: Optional[dict] = None
    ) -> Optional[TestStep]:
        """
        使用LLM解析单个步骤
        
        Args:
            natural_step: 单个自然语言步骤
            context: 上下文信息
        
        Returns:
            TestStep: 结构化步骤，如果解析失败则返回None
        """
        if not self.llm:
            return None
        
        # 构建更简洁的prompt，减少Token消耗
        system_prompt = """将单个测试步骤转为JSON，仅包含必要字段。

支持action：navigate, click, input, select, assert, wait, scroll, upload

示例：{"action": "click", "element_name": "登录按钮"}"""
        
        user_prompt = f"解析：{natural_step}"
        
        try:
            messages = [
                SystemMessage(content=system_prompt),
                UserMessage(content=user_prompt)
            ]
            
            # 调用LLM
            response = await self.llm.ainvoke(messages)
            
            # 解析响应
            response_text = str(response.content) if hasattr(response, 'content') else str(response)  # type: ignore
            
            # 提取JSON
            json_match = re.search(r'\{[^{}]*\}', response_text, re.DOTALL)
            if not json_match:
                logger.warning("LLM响应中未找到JSON")
                return None
            
            json_str = json_match.group(0)
            step_data = json.loads(json_str)
            
            # 转换为TestStep
            action = step_data.get('action', 'click')
            try:
                action_enum = ActionType(action.lower())
            except ValueError:
                action_enum = ActionType.CLICK
            
            return TestStep(
                action=action_enum,
                element_name=step_data.get('element_name'),
                value=step_data.get('value'),
                url=step_data.get('url'),
                confidence=0.85  # LLM解析置信度
            )
        
        except Exception as e:
            logger.warning(f"LLM解析单个步骤失败: {e}")
            return None
    
    async def parse_single_assertion(
        self,
        natural_assertion: str
    ) -> Assertion:
        """
        解析单个自然语言断言（新架构方法）
        
        Args:
            natural_assertion: 单个自然语言断言（如 "页面包含欢迎信息"）
        
        Returns:
            Assertion: 结构化断言
        """
        logger.debug(f"解析单个断言: {natural_assertion}")
        
        # 直接使用现有的 _parse_assertion 方法
        assertion = self._parse_assertion(natural_assertion)
        if assertion:
            logger.debug(f"  → 断言解析结果: {assertion.type} - {assertion.expected}")
            return assertion
        else:
            # 兜底：返回一个基本的文本包含断言
            logger.warning(f"无法解析断言，使用默认解析: {natural_assertion}")
            return Assertion(
                type=AssertionType.TEXT_CONTAINS,
                element="页面",
                expected=natural_assertion
            )

