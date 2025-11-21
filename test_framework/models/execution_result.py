"""
执行结果数据模型
"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, List, Dict, Any
from datetime import datetime


class ExecutionStatus(str, Enum):
    """执行状态"""
    PENDING = "pending"
    RUNNING = "running"
    PASSED = "passed"
    FAILED = "failed"
    ERROR = "error"
    SKIPPED = "skipped"


@dataclass
class StepResult:
    """步骤执行结果"""
    step_number: int  # 步骤编号
    action: str  # 操作类型
    element_name: Optional[str] = None  # 元素名称
    value: Optional[str] = None  # 输入值/选择值
    url: Optional[str] = None  # 导航URL
    query: Optional[str] = None  # 提取查询
    status: ExecutionStatus = ExecutionStatus.PENDING  # 执行状态
    error_message: Optional[str] = None  # 错误信息
    duration: float = 0.0  # 执行耗时（秒）
    screenshot_path: Optional[str] = None  # 截图路径
    actual_value: Optional[str] = None  # 实际值（用于断言）
    timestamp: datetime = field(default_factory=datetime.now)
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "step_number": self.step_number,
            "action": self.action,
            "element_name": self.element_name,
            "value": self.value,
            "url": self.url,
            "query": self.query,
            "status": self.status.value,
            "error_message": self.error_message,
            "duration": self.duration,
            "screenshot_path": self.screenshot_path,
            "actual_value": self.actual_value,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class TestResult:
    """测试结果"""
    test_case_name: str  # 测试用例名称
    status: ExecutionStatus = ExecutionStatus.PENDING  # 执行状态
    steps: List[StepResult] = field(default_factory=list)  # 步骤结果
    error_message: Optional[str] = None  # 错误信息
    duration: float = 0.0  # 总耗时（秒）
    start_time: Optional[datetime] = None  # 开始时间
    end_time: Optional[datetime] = None  # 结束时间
    screenshots: List[str] = field(default_factory=list)  # 截图列表
    variables_used: Dict[str, Any] = field(default_factory=dict)  # 使用的变量
    json_report_path: Optional[str] = None  # JSON报告文件路径（相对于报告根目录）
    
    def to_dict(self) -> Dict[str, Any]:
        """转换为字典"""
        return {
            "test_case_name": self.test_case_name,
            "status": self.status.value,
            "steps": [step.to_dict() for step in self.steps],
            "error_message": self.error_message,
            "duration": self.duration,
            "start_time": self.start_time.isoformat() if self.start_time else None,
            "end_time": self.end_time.isoformat() if self.end_time else None,
            "screenshots": self.screenshots,
            "variables_used": self.variables_used,
        }
    
    def is_successful(self) -> bool:
        """检查是否成功"""
        return self.status == ExecutionStatus.PASSED
    
    def has_errors(self) -> bool:
        """检查是否有错误"""
        return self.status in (ExecutionStatus.FAILED, ExecutionStatus.ERROR)

