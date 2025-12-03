"""
测试报告生成模块
"""

try:
    from test_framework.report.generator import ReportGenerator
    __all__ = ['ReportGenerator']
except ImportError:
    # 如果导入失败，延迟导入
    __all__ = ['ReportGenerator']
    
    def __getattr__(name: str):
        if name == "ReportGenerator":
            from test_framework.report.generator import ReportGenerator
            return ReportGenerator
        raise AttributeError(f"module '{__name__}' has no attribute '{name}'")

