"""自定义异常类

用于提供清晰的错误信息，帮助用户理解和调试问题
"""


class TestFrameworkError(Exception):
    """测试框架基础异常类
    
    所有框架自定义异常都应继承此类
    """
    
    def __init__(self, message: str, error_code: str = "UNKNOWN_ERROR", details: dict = None):
        """初始化异常
        
        Args:
            message: 错误信息
            error_code: 错误代码，用于快速识别错误类型
            details: 错误详情，包含更多调试信息
        """
        super().__init__(message)
        self.error_code = error_code
        self.details = details or {}
    
    def __str__(self):
        """返回格式化的错误信息
        
        Returns:
            格式化的错误信息
        """
        if self.details:
            return f"[{self.error_code}] {self.args[0]} - 详情: {self.details}"
        return f"[{self.error_code}] {self.args[0]}"
    
    def to_dict(self):
        """将异常转换为字典格式
        
        Returns:
            包含错误信息的字典
        """
        return {
            "error_code": self.error_code,
            "message": self.args[0],
            "details": self.details
        }


class ConfigurationError(TestFrameworkError):
    """配置错误
    
    当配置文件无效或缺少必要配置时抛出
    """
    
    def __init__(self, message: str, details: dict = None):
        super().__init__(message, "CONFIGURATION_ERROR", details)


class ParserError(TestFrameworkError):
    """解析错误
    
    当解析自然语言用例或结构化用例时抛出
    """
    
    def __init__(self, message: str, details: dict = None):
        super().__init__(message, "PARSER_ERROR", details)


class DOMProcessingError(TestFrameworkError):
    """DOM处理错误
    
    当提取或处理DOM时抛出
    """
    
    def __init__(self, message: str, details: dict = None):
        super().__init__(message, "DOM_PROCESSING_ERROR", details)


class ElementNotFoundError(TestFrameworkError):
    """元素未找到错误
    
    当无法找到指定的DOM元素时抛出
    """
    
    def __init__(self, message: str, details: dict = None):
        super().__init__(message, "ELEMENT_NOT_FOUND_ERROR", details)


class ExecutionError(TestFrameworkError):
    """执行错误
    
    当执行测试用例或步骤时抛出
    """
    
    def __init__(self, message: str, details: dict = None):
        super().__init__(message, "EXECUTION_ERROR", details)


class AssertionError(TestFrameworkError):
    """断言错误
    
    当断言失败时抛出
    """
    
    def __init__(self, message: str, details: dict = None):
        super().__init__(message, "ASSERTION_ERROR", details)


class LLMError(TestFrameworkError):
    """LLM调用错误
    
    当调用LLM API时抛出
    """
    
    def __init__(self, message: str, details: dict = None):
        super().__init__(message, "LLM_ERROR", details)


class BrowserError(TestFrameworkError):
    """浏览器操作错误
    
    当执行浏览器操作时抛出
    """
    
    def __init__(self, message: str, details: dict = None):
        super().__init__(message, "BROWSER_ERROR", details)


class ReportGenerationError(TestFrameworkError):
    """报告生成错误
    
    当生成测试报告时抛出
    """
    
    def __init__(self, message: str, details: dict = None):
        super().__init__(message, "REPORT_GENERATION_ERROR", details)


class StorageError(TestFrameworkError):
    """存储错误
    
    当使用存储服务时抛出
    """
    
    def __init__(self, message: str, details: dict = None):
        super().__init__(message, "STORAGE_ERROR", details)


class ValidationError(TestFrameworkError):
    """数据验证错误
    
    当数据验证失败时抛出，例如测试用例格式错误、配置参数无效等
    """
    
    def __init__(self, message: str, details: dict = None):
        super().__init__(message, "VALIDATION_ERROR", details)


class NetworkError(TestFrameworkError):
    """网络错误
    
    当网络请求失败时抛出，例如LLM API请求超时、浏览器网络问题等
    """
    
    def __init__(self, message: str, details: dict = None):
        super().__init__(message, "NETWORK_ERROR", details)


class TimeoutError(TestFrameworkError):
    """超时错误
    
    当操作超时时抛出，例如元素定位超时、页面加载超时等
    """
    
    def __init__(self, message: str, details: dict = None):
        super().__init__(message, "TIMEOUT_ERROR", details)


class ComponentError(TestFrameworkError):
    """组件错误
    
    当自定义组件处理失败时抛出
    """
    
    def __init__(self, message: str, details: dict = None):
        super().__init__(message, "COMPONENT_ERROR", details)


class RecognitionError(TestFrameworkError):
    """元素识别错误
    
    当元素识别失败时抛出，例如无法从自然语言匹配到DOM元素等
    """
    
    def __init__(self, message: str, details: dict = None):
        super().__init__(message, "RECOGNITION_ERROR", details)


class StrategyError(TestFrameworkError):
    """策略执行错误
    
    当执行策略失败时抛出，例如动态调整策略失败、智能回退策略失败等
    """
    
    def __init__(self, message: str, details: dict = None):
        super().__init__(message, "STRATEGY_ERROR", details)


class StepExecutionError(ExecutionError):
    """测试步骤执行错误
    
    当单个测试步骤执行失败时抛出，继承自ExecutionError
    """
    
    def __init__(self, message: str, step_index: int = None, step_content: str = None, details: dict = None):
        super().__init__(message, {
            "step_index": step_index,
            "step_content": step_content,
            **(details or {})
        })
        self.error_code = "STEP_EXECUTION_ERROR"


class CaseExecutionError(ExecutionError):
    """测试用例执行错误
    
    当整个测试用例执行失败时抛出，继承自ExecutionError
    """
    
    def __init__(self, message: str, case_name: str = None, details: dict = None):
        super().__init__(message, {
            "case_name": case_name,
            **(details or {})
        })
        self.error_code = "CASE_EXECUTION_ERROR"
