"""
配置加载器
从 configs/ 目录读取配置文件，支持测试框架的配置管理
"""

import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class ConfigLoader:
    """配置加载器 - 从 configs/ 目录读取配置"""
    
    def __init__(self, configs_dir: str | Path = "configs"):
        """
        初始化配置加载器
        
        Args:
            configs_dir: 配置文件目录路径
        """
        self.configs_dir = Path(configs_dir)
        if not self.configs_dir.exists():
            raise FileNotFoundError(f"配置目录不存在: {self.configs_dir}")
    
    def load_ai_config(self) -> Dict[str, Any]:
        """
        加载 AI 配置 (ai_config.json)
        
        Returns:
            AI 配置字典
        """
        config_file = self.configs_dir / "ai_config.json"
        if not config_file.exists():
            logger.warning(f"AI 配置文件不存在: {config_file}")
            return {}
        
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
            logger.info(f"已加载 AI 配置: {config_file}")
            return config
        except Exception as e:
            logger.error(f"加载 AI 配置失败: {e}")
            return {}
    
    def load_agents_llm_config(self) -> Dict[str, Any]:
        """
        加载 Agents LLM 配置 (agents_llm_config.json)
        
        Returns:
            Agents LLM 配置字典
        """
        config_file = self.configs_dir / "agents_llm_config.json"
        if not config_file.exists():
            logger.warning(f"Agents LLM 配置文件不存在: {config_file}")
            return {}
        
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
            logger.info(f"已加载 Agents LLM 配置: {config_file}")
            return config
        except Exception as e:
            logger.error(f"加载 Agents LLM 配置失败: {e}")
            return {}
    
    def load_test_config(self, config_name: str) -> Dict[str, Any]:
        """
        加载测试配置（如 金牛财经.json）
        
        Args:
            config_name: 配置文件名（如 "金牛财经.json"）
            
        Returns:
            测试配置字典
        """
        config_file = self.configs_dir / config_name
        if not config_file.exists():
            logger.warning(f"测试配置文件不存在: {config_file}")
            return {}
        
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
            logger.info(f"已加载测试配置: {config_file}")
            return config
        except Exception as e:
            logger.error(f"加载测试配置失败: {e}")
            return {}
    
    def get_default_llm_provider(self) -> Optional[Dict[str, Any]]:
        """
        获取默认的 LLM 提供商配置（优先 qwen）
        
        Returns:
            默认 LLM 提供商配置
        """
        ai_config = self.load_ai_config()
        
        # 获取默认提供商
        default_provider_name = ai_config.get("default_provider", "qwen")
        llm_providers = ai_config.get("llm_providers", {})
        
        # 优先使用 qwen
        if "qwen" in llm_providers and llm_providers["qwen"].get("enabled", True):
            default_provider = llm_providers["qwen"]
            logger.info(f"使用默认 LLM 提供商: qwen")
            return default_provider
        
        # 如果 qwen 不可用，使用配置的默认提供商
        if default_provider_name in llm_providers:
            provider = llm_providers[default_provider_name]
            if provider.get("enabled", True):
                logger.info(f"使用默认 LLM 提供商: {default_provider_name}")
                return provider
        
        # 如果默认提供商不可用，查找第一个可用的提供商
        for provider_name, provider_config in llm_providers.items():
            if provider_config.get("enabled", True):
                logger.info(f"使用可用的 LLM 提供商: {provider_name}")
                return provider_config
        
        logger.warning("没有找到可用的 LLM 提供商")
        return None
    
    def get_llm_config_for_browser_use(self) -> Dict[str, Any]:
        """
        获取适用于 browser-use 的 LLM 配置
        
        Returns:
            browser-use LLM 配置字典
        """
        provider = self.get_default_llm_provider()
        if not provider:
            return {}
        
        # 根据提供商类型返回不同的配置
        provider_name = provider.get("model", "").lower()
        
        config = {
            "model": provider.get("model"),
            "api_key": provider.get("api_key"),
            "base_url": provider.get("base_url"),
            "timeout": provider.get("timeout", 30),
        }
        
        # 如果是 qwen，需要特殊处理
        if "qwen" in provider_name or provider.get("base_url", "").startswith("https://dashscope"):
            # Qwen 使用 OpenAI 兼容接口
            config["provider"] = "openai"  # browser-use 可能使用 openai 兼容接口
            config["base_url"] = provider.get("base_url")
        
        return config

