"""
LLM 工厂
根据配置创建合适的 LLM 实例，优先使用 qwen
"""

import logging
from pathlib import Path
from typing import Optional

from test_framework.llm.base import BaseLLM

from test_framework.utils.config_loader import ConfigLoader

logger = logging.getLogger(__name__)


class LLMFactory:
    """LLM 工厂 - 根据配置创建 LLM 实例"""
    
    def __init__(self, configs_dir: str | Path = "configs"):
        """
        初始化 LLM 工厂
        
        Args:
            configs_dir: 配置文件目录
        """
        self.config_loader = ConfigLoader(configs_dir)
    
    def create_llm(self, provider: Optional[str] = None) -> BaseLLM:
        """
        创建 LLM 实例
        
        Args:
            provider: 指定提供商（如 "qwen"），如果为 None 则使用默认（优先 qwen）
            
        Returns:
            LLM 实例
        """
        # 如果没有指定提供商，获取默认配置
        if provider is None:
            provider_config = self.config_loader.get_default_llm_provider()
        else:
            ai_config = self.config_loader.load_ai_config()
            llm_providers = ai_config.get("llm_providers", {})
            provider_config = llm_providers.get(provider)
        
        if not provider_config:
            raise ValueError(f"无法找到 LLM 提供商配置: {provider}")
        
        # 根据提供商类型创建 LLM 实例
        provider_name = provider or provider_config.get("model", "").lower()
        api_key = provider_config.get("api_key")
        base_url = provider_config.get("base_url")
        model = provider_config.get("model")
        
        if not model:
            raise ValueError(f"LLM 模型名称未配置: {provider}")
        
        if not api_key:
            raise ValueError(f"API Key 未配置: {provider}")
        
        # 导入 LLM 类
        from test_framework.llm.providers import ChatOpenAI
        
        # Qwen 使用 OpenAI 兼容接口
        if "qwen" in provider_name or (base_url and "dashscope" in base_url):
            logger.info(f"创建 Qwen LLM 实例: {model}")
            return ChatOpenAI(
                model=model,
                api_key=api_key,
                base_url=base_url or "https://dashscope.aliyuncs.com/compatible-mode/v1",
            )
        
        # DeepSeek
        elif "deepseek" in provider_name:
            logger.info(f"创建 DeepSeek LLM 实例: {model}")
            # DeepSeek 也使用 OpenAI 兼容接口
            return ChatOpenAI(
                model=model,
                api_key=api_key,
                base_url=base_url or "https://api.deepseek.com/v1",
            )
        
        # OpenAI
        elif "openai" in provider_name:
            logger.info(f"创建 OpenAI LLM 实例: {model}")
            return ChatOpenAI(
                model=model,
                api_key=api_key,
                base_url=base_url,
            )
        
        else:
            # 默认使用 OpenAI 兼容接口
            logger.info(f"创建 LLM 实例（OpenAI 兼容）: {model}")
            return ChatOpenAI(
                model=model,
                api_key=api_key,
                base_url=base_url,
            )
    
    def create_default_llm(self) -> BaseLLM:
        """
        创建默认 LLM 实例（优先 qwen）
        
        Returns:
            LLM 实例
        """
        return self.create_llm(provider=None)

