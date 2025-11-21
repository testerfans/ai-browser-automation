"""
执行策略
定义不同的执行策略和策略选择逻辑
"""

import logging
from enum import Enum
from typing import Optional

logger = logging.getLogger(__name__)


class ExecutionStrategyType(str, Enum):
    """执行策略类型"""
    PRECISE_FIRST = "precise_first"  # 精准用例优先
    AI_FIRST = "ai_first"  # AI 辅助优先
    HYBRID = "hybrid"  # 混合策略


class ExecutionStrategy:
    """执行策略管理器"""
    
    def __init__(self, strategy_type: ExecutionStrategyType = ExecutionStrategyType.PRECISE_FIRST):
        """
        初始化执行策略
        
        Args:
            strategy_type: 策略类型
        """
        self.strategy_type = strategy_type
    
    def should_use_precise_case(self, confidence: float) -> bool:
        """
        判断是否应该使用精准用例
        
        Args:
            confidence: 精准用例的可信度
            
        Returns:
            是否使用精准用例
        """
        if self.strategy_type == ExecutionStrategyType.PRECISE_FIRST:
            return confidence > 0.9
        elif self.strategy_type == ExecutionStrategyType.AI_FIRST:
            return confidence > 0.95  # AI 优先策略要求更高的可信度
        elif self.strategy_type == ExecutionStrategyType.HYBRID:
            return confidence > 0.85  # 混合策略降低阈值
        else:
            return confidence > 0.9  # 默认

