"""阶段二：精准用例生成模块"""

# from test_framework.generator.precise_case_generator import PreciseCaseGenerator  # 已废弃
from test_framework.generator.element_matcher import ElementMatcher  # 仍在使用，待整合到strategies

__all__ = [
    "PreciseCaseGenerator",
    "ElementMatcher",
]

