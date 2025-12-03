"""
LLM 消息类型
基于 browser-use 的消息类型，简化并适配我们的需求
"""

from typing import Literal, Union
from dataclasses import dataclass


@dataclass
class BaseMessage:
    """消息基类"""
    content: str
    role: str


@dataclass
class SystemMessage(BaseMessage):
    """系统消息"""
    role: Literal['system'] = 'system'
    
    def __init__(self, content: str):
        self.content = content
        self.role = 'system'
    
    @property
    def text(self) -> str:
        """获取文本内容"""
        return self.content


@dataclass
class UserMessage(BaseMessage):
    """用户消息"""
    role: Literal['user'] = 'user'
    
    def __init__(self, content: str):
        self.content = content
        self.role = 'user'
    
    @property
    def text(self) -> str:
        """获取文本内容"""
        return self.content


@dataclass
class AssistantMessage(BaseMessage):
    """助手消息"""
    role: Literal['assistant'] = 'assistant'
    
    def __init__(self, content: str):
        self.content = content
        self.role = 'assistant'
    
    @property
    def text(self) -> str:
        """获取文本内容"""
        return self.content

