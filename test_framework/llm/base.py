"""
LLM 基础接口
基于 browser-use 的 BaseChatModel，简化并适配我们的需求
"""

from typing import Protocol, TypeVar, Generic, Optional, List, overload, runtime_checkable
from dataclasses import dataclass

from test_framework.llm.messages import BaseMessage

T = TypeVar('T')


@dataclass
class ChatUsage:
    """LLM 使用统计"""
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0


@dataclass
class ChatCompletion(Generic[T]):
    """LLM 响应"""
    completion: T
    content: str = ""
    usage: Optional[ChatUsage] = None
    thinking: Optional[str] = None
    stop_reason: Optional[str] = None
    
    def __init__(
        self,
        completion: T,
        content: Optional[str] = None,
        usage: Optional[ChatUsage] = None,
        thinking: Optional[str] = None,
        stop_reason: Optional[str] = None
    ):
        self.completion = completion
        self.content = content if content is not None else str(completion)
        self.usage = usage
        self.thinking = thinking
        self.stop_reason = stop_reason


@runtime_checkable
class BaseLLM(Protocol):
    """LLM 接口协议"""
    
    model: str
    
    @property
    def provider(self) -> str:
        """LLM 提供商名称"""
        ...
    
    @overload
    async def ainvoke(
        self,
        messages: List[BaseMessage],
        output_format: None = None
    ) -> ChatCompletion[str]:
        ...
    
    @overload
    async def ainvoke(
        self,
        messages: List[BaseMessage],
        output_format: type[T]
    ) -> ChatCompletion[T]:
        ...
    
    async def ainvoke(
        self,
        messages: List[BaseMessage],
        output_format: Optional[type[T]] = None
    ) -> ChatCompletion[T] | ChatCompletion[str]:
        """
        调用 LLM
        
        Args:
            messages: 消息列表
            output_format: 输出格式（Pydantic 模型类）
        
        Returns:
            ChatCompletion 对象
        """
        ...

