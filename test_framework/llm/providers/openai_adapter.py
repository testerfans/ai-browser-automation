"""
OpenAI 兼容的 LLM 适配器
支持 OpenAI、Qwen、DeepSeek 等使用 OpenAI 兼容接口的模型
"""

import json
import logging
from typing import Optional, List, TypeVar, overload, Any
from dataclasses import dataclass

from openai import AsyncOpenAI
from pydantic import BaseModel, ValidationError

from test_framework.llm.base import BaseLLM, ChatCompletion, ChatUsage
from test_framework.llm.messages import BaseMessage, SystemMessage, UserMessage, AssistantMessage

logger = logging.getLogger(__name__)

T = TypeVar('T', bound=BaseModel)


@dataclass
class ChatOpenAI(BaseLLM):
    """
    OpenAI 兼容的 LLM 适配器
    支持 OpenAI、Qwen、DeepSeek 等
    """
    
    model: str
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    temperature: float = 0.2
    max_tokens: Optional[int] = None
    timeout: float = 90.0
    
    def __post_init__(self):
        """初始化 OpenAI 客户端"""
        self._client: Optional[AsyncOpenAI] = None
    
    @property
    def provider(self) -> str:
        """LLM 提供商名称"""
        if self.base_url and "dashscope" in self.base_url:
            return "qwen"
        elif self.base_url and "deepseek" in self.base_url:
            return "deepseek"
        else:
            return "openai"
    
    def _get_client(self) -> AsyncOpenAI:
        """获取 OpenAI 客户端"""
        if self._client is None:
            client_params = {
                'api_key': self.api_key,
                'timeout': self.timeout,
            }
            if self.base_url:
                client_params['base_url'] = self.base_url
            self._client = AsyncOpenAI(**client_params)
        return self._client
    
    def _serialize_messages(self, messages: List[BaseMessage]) -> List[dict[str, Any]]:
        """序列化消息为 OpenAI 格式"""
        openai_messages = []
        for msg in messages:
            if isinstance(msg, SystemMessage):
                openai_messages.append({
                    'role': 'system',
                    'content': msg.content
                })
            elif isinstance(msg, UserMessage):
                openai_messages.append({
                    'role': 'user',
                    'content': msg.content
                })
            elif isinstance(msg, AssistantMessage):
                openai_messages.append({
                    'role': 'assistant',
                    'content': msg.content
                })
        return openai_messages
    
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
        client = self._get_client()
        openai_messages = self._serialize_messages(messages)
        
        # 准备请求参数
        request_params: dict[str, Any] = {
            'model': self.model,
            'messages': openai_messages,
            'temperature': self.temperature,
        }
        
        if self.max_tokens:
            request_params['max_tokens'] = self.max_tokens
        
        # 如果有输出格式，使用 JSON 模式
        if output_format is not None:
            # 生成 JSON Schema
            try:
                json_schema = output_format.model_json_schema()
                request_params['response_format'] = {
                    'type': 'json_schema',
                    'json_schema': {
                        'name': 'response',
                        'strict': True,
                        'schema': json_schema,
                    }
                }
            except Exception as e:
                logger.warning(f"无法生成 JSON Schema，使用普通模式: {e}")
        
        try:
            # 调用 OpenAI API
            response = await client.chat.completions.create(**request_params)
            
            # 提取响应内容
            choice = response.choices[0]
            content = choice.message.content or ""
            
            # 提取使用统计
            usage = None
            if response.usage:
                usage = ChatUsage(
                    prompt_tokens=response.usage.prompt_tokens or 0,
                    completion_tokens=response.usage.completion_tokens or 0,
                    total_tokens=response.usage.total_tokens or 0,
                )
            
            # 解析输出格式
            if output_format is not None:
                try:
                    # 尝试解析 JSON
                    if content.startswith('```json'):
                        # 提取 JSON 代码块
                        json_start = content.find('{')
                        json_end = content.rfind('}') + 1
                        if json_start >= 0 and json_end > json_start:
                            content = content[json_start:json_end]
                    elif content.startswith('```'):
                        # 提取代码块内容
                        lines = content.split('\n')
                        content = '\n'.join(lines[1:-1])
                    
                    parsed = output_format.model_validate_json(content)
                    return ChatCompletion(
                        completion=parsed,
                        content=content,
                        usage=usage,
                        stop_reason=choice.finish_reason,
                    )
                except (json.JSONDecodeError, ValidationError) as e:
                    logger.error(f"解析结构化输出失败: {e}, 内容: {content[:200]}")
                    # 降级到字符串输出
                    return ChatCompletion(
                        completion=content,  # type: ignore
                        content=content,
                        usage=usage,
                        stop_reason=choice.finish_reason,
                    )
            else:
                # 字符串输出
                return ChatCompletion(
                    completion=content,  # type: ignore
                    content=content,
                    usage=usage,
                    stop_reason=choice.finish_reason,
                )
        
        except Exception as e:
            logger.error(f"LLM 调用失败: {e}")
            raise

