"""
变量解析器
解析变量定义和引用，执行变量替换
"""

import re
import logging
from typing import Dict, Any

from test_framework.models.test_case import StructuredTestCase, TestStep
from test_framework.parser.data_generator import DataGenerator

logger = logging.getLogger(__name__)


class VariableResolver:
    """变量解析器"""
    
    # 变量引用模式：${var_name}
    VAR_REF_PATTERN = re.compile(r'\$\{([^}]+)\}')
    
    def __init__(self, data_generator: DataGenerator):
        """
        初始化变量解析器
        
        Args:
            data_generator: 数据生成器
        """
        self.data_generator = data_generator
    
    async def resolve_variables(self, variable_definitions: Dict[str, str]) -> Dict[str, Any]:
        """
        解析变量定义并生成实际值
        
        Args:
            variable_definitions: 变量定义字典，如 {"username": "$name(\"CH\")", "password": "$text(10)"}
            
        Returns:
            解析后的变量字典，如 {"username": "张三", "password": "aB3dE5fG7h"}
        """
        resolved = {}
        
        for var_name, var_expression in variable_definitions.items():
            try:
                # 执行内置函数生成实际值
                value = self.data_generator.generate(var_expression)
                resolved[var_name] = value
                logger.debug(f"变量 {var_name} 解析为: {value}")
            except Exception as e:
                logger.error(f"变量 {var_name} 解析失败: {e}")
                raise ValueError(f"变量 {var_name} 解析失败: {var_expression}") from e
        
        return resolved
    
    def replace_variables_in_case(
        self,
        structured_case: StructuredTestCase,
        variables: Dict[str, Any]
    ) -> StructuredTestCase:
        """
        替换用例步骤中的变量引用为实际值
        
        Args:
            structured_case: 结构化用例
            variables: 已解析的变量字典
            
        Returns:
            替换后的结构化用例
        """
        for step in structured_case.steps:
            # 替换 value 中的变量引用
            if step.value:
                step.value = self._replace_var_refs(step.value, variables)
            
            # 替换 expected 中的变量引用
            if step.expected:
                step.expected = self._replace_var_refs(step.expected, variables)
            
            # 替换 url 中的变量引用
            if step.url:
                step.url = self._replace_var_refs(step.url, variables)
        
        # 替换断言中的变量引用
        for assertion in structured_case.assertions:
            if isinstance(assertion, dict):
                for key, value in assertion.items():
                    if isinstance(value, str):
                        assertion[key] = self._replace_var_refs(value, variables)
        
        return structured_case
    
    def _replace_var_refs(self, text: str, variables: Dict[str, Any]) -> str:
        """
        替换文本中的变量引用
        
        Args:
            text: 包含变量引用的文本，如 "用户名是 ${username}"
            variables: 变量字典
            
        Returns:
            替换后的文本，如 "用户名是 张三"
        """
        def replace_match(match):
            var_name = match.group(1)
            if var_name in variables:
                return str(variables[var_name])
            else:
                logger.warning(f"变量 {var_name} 未定义")
                return match.group(0)  # 保持原样
        
        return self.VAR_REF_PATTERN.sub(replace_match, text)
    
    def extract_variable_refs(self, text: str) -> list[str]:
        """
        提取文本中的所有变量引用
        
        Args:
            text: 文本
            
        Returns:
            变量名列表
        """
        return self.VAR_REF_PATTERN.findall(text)

