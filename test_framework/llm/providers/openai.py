"""
OpenAI 兼容的 LLM 适配器
支持 OpenAI、Qwen、DeepSeek 等使用 OpenAI 兼容接口的模型
"""

import json
import logging
from dataclasses import dataclass
from typing import Any, Optional, List, TypeVar, overload

import httpx
from openai import AsyncOpenAI
from pydantic import BaseModel

from test_framework.llm.base import BaseLLM, ChatCompletion, ChatUsage
from test_framework.llm.messages import BaseMessage, SystemMessage, UserMessage

logger = logging.getLogger(__name__)

T = TypeVar('T', bound=BaseModel)


@dataclass
class ChatOpenAI(BaseLLM):
    """
    OpenAI 兼容的 LLM 适配器
    支持 OpenAI、Qwen、DeepSeek 等使用 OpenAI 兼容接口的模型
    """
    
    model: str
    api_key: Optional[str] = None
    base_url: Optional[str] = None
    temperature: float = 0.2
    max_tokens: Optional[int] = None
    timeout: float = 60.0
    max_retries: int = 3
    
    def __post_init__(self):
        """初始化客户端"""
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
                'max_retries': self.max_retries,
            }
            if self.base_url:
                client_params['base_url'] = self.base_url
            self._client = AsyncOpenAI(**client_params)
        return self._client
    
    def _serialize_messages(self, messages: List[BaseMessage]) -> List[dict[str, str]]:
        """序列化消息为 OpenAI 格式"""
        result = []
        for msg in messages:
            role = msg.role
            content = msg.content
            result.append({
                'role': role,
                'content': content
            })
        return result
    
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
        params: dict[str, Any] = {
            'model': self.model,
            'messages': openai_messages,
            'temperature': self.temperature,
        }
        
        if self.max_tokens:
            params['max_tokens'] = self.max_tokens
        
        # 如果指定了输出格式，使用 JSON 模式
        if output_format is not None:
            # 生成 JSON Schema
            schema = output_format.model_json_schema()
            params['response_format'] = {'type': 'json_object'}
            # 将 schema 添加到系统提示中
            if messages and isinstance(messages[0], SystemMessage):
                messages[0].content += f"\n\n请以以下 JSON Schema 格式返回结果：\n{json.dumps(schema, ensure_ascii=False, indent=2)}"
            else:
                messages.insert(0, SystemMessage(
                    f"请以以下 JSON Schema 格式返回结果：\n{json.dumps(schema, ensure_ascii=False, indent=2)}"
                ))
            openai_messages = self._serialize_messages(messages)
            params['messages'] = openai_messages
        
        try:
            response = await client.chat.completions.create(**params)
            
            # 提取内容
            content = response.choices[0].message.content or ""
            
            # 提取使用统计
            usage = None
            if response.usage:
                usage = ChatUsage(
                    prompt_tokens=response.usage.prompt_tokens or 0,
                    completion_tokens=response.usage.completion_tokens or 0,
                    total_tokens=response.usage.total_tokens or 0
                )
            
            # 提取思考内容（如果有）
            thinking = None
            if hasattr(response.choices[0].message, 'thinking'):
                thinking = response.choices[0].message.thinking
            
            # 提取停止原因
            stop_reason = response.choices[0].finish_reason
            
            # 如果指定了输出格式，解析 JSON
            if output_format is not None:
                try:
                    json_data = json.loads(content)
                    completion = output_format(**json_data)
                except (json.JSONDecodeError, Exception) as e:
                    logger.warning(f"解析结构化输出失败: {e}, 内容: {content}")
                    # 尝试从内容中提取 JSON
                    import re
                    json_match = re.search(r'\{.*\}', content, re.DOTALL)
                    if json_match:
                        json_data = json.loads(json_match.group())
                        completion = output_format(**json_data)
                    else:
                        raise ValueError(f"无法解析结构化输出: {content}")
            else:
                completion = content
            
            return ChatCompletion(
                completion=completion,
                content=content,
                usage=usage,
                thinking=thinking,
                stop_reason=stop_reason
            )
        
        except Exception as e:
            logger.error(f"LLM 调用失败: {e}")
            raise

