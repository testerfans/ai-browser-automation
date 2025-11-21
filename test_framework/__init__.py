"""
UI 自动化测试框架
自然语言驱动的自动化测试框架

核心特性：
1. 自然语言用例 → 结构化用例
2. 步骤级动态处理（实时解析、匹配、执行）
3. 智能元素匹配（精确、模糊、LLM 语义匹配）
4. 断言验证引擎
5. 完整的测试报告生成

框架已完全独立，不依赖 browser-use。
"""

__version__ = "0.1.0"

__all__ = [
    "__version__",
]

# 延迟导入机制（避免启动时的性能问题）
def __getattr__(name: str):
    """延迟导入主要类和函数"""
    if name == "NaturalLanguageCase":
        from test_framework.models.test_case import NaturalLanguageCase
        return NaturalLanguageCase
    elif name == "StructuredTestCase":
        from test_framework.models.test_case import StructuredTestCase
        return StructuredTestCase
    elif name == "PreciseTestCase":
        from test_framework.models.test_case import PreciseTestCase
        return PreciseTestCase
    elif name == "TestStep":
        from test_framework.models.test_case import TestStep
        return TestStep
    elif name == "PreciseStep":
        from test_framework.models.test_case import PreciseStep
        return PreciseStep
    elif name == "ActionType":
        from test_framework.models.test_case import ActionType
        return ActionType
    elif name == "NaturalLanguageParser":
        from test_framework.parser.natural_language_parser import NaturalLanguageParser
        return NaturalLanguageParser
    elif name == "DataGenerator":
        from test_framework.parser.data_generator import DataGenerator
        return DataGenerator
    elif name == "VariableResolver":
        from test_framework.parser.variable_resolver import VariableResolver
        return VariableResolver
    elif name == "ElementMatcher":
        from test_framework.generator.element_matcher import ElementMatcher
        return ElementMatcher
    elif name == "TestCaseStorage":
        from test_framework.storage.case_storage import TestCaseStorage
        return TestCaseStorage
    elif name == "ReportGenerator":
        from test_framework.report.generator import ReportGenerator
        return ReportGenerator
    elif name == "SimilarityMatcher":
        from test_framework.storage.similarity_matcher import SimilarityMatcher
        return SimilarityMatcher
    elif name == "TestResult":
        from test_framework.models.execution_result import TestResult
        return TestResult
    elif name == "StepResult":
        from test_framework.models.execution_result import StepResult
        return StepResult
    elif name == "ExecutionStatus":
        from test_framework.models.execution_result import ExecutionStatus
        return ExecutionStatus
    
    raise AttributeError(f"module '{__name__}' has no attribute '{name}'")
