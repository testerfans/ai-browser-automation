"""
环境变量管理器
将配置文件的 AI 配置更新到 .env 文件中
"""

import os
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)


class EnvManager:
    """环境变量管理器"""
    
    def __init__(self, env_file: str | Path = ".env", configs_dir: str | Path = "configs"):
        """
        初始化环境变量管理器
        
        Args:
            env_file: .env 文件路径
            configs_dir: 配置文件目录
        """
        self.env_file = Path(env_file)
        self.configs_dir = Path(configs_dir)
    
    def update_env_from_config(self, priority_provider: str = "qwen") -> bool:
        """
        从配置文件更新 .env 文件
        
        Args:
            priority_provider: 优先使用的提供商（默认 qwen）
            
        Returns:
            是否成功更新
        """
        try:
            # 加载 AI 配置
            ai_config = self._load_ai_config()
            llm_providers = ai_config.get("llm_providers", {})
            
            # 读取现有的 .env 文件
            env_vars = self._read_env_file()
            
            # 优先使用指定的提供商
            if priority_provider in llm_providers:
                provider = llm_providers[priority_provider]
                if provider.get("enabled", True):
                    logger.info(f"更新 .env 文件，优先使用 {priority_provider} 模型")
                    self._update_env_for_provider(env_vars, priority_provider, provider)
            
            # 更新其他提供商的配置（作为备选）
            for provider_name, provider_config in llm_providers.items():
                if provider_name != priority_provider and provider_config.get("enabled", True):
                    self._update_env_for_provider(env_vars, provider_name, provider_config, is_primary=False)
            
            # 设置默认 LLM
            default_provider = ai_config.get("default_provider", priority_provider)
            if default_provider in llm_providers:
                env_vars["DEFAULT_LLM"] = default_provider
            
            # 写入 .env 文件
            self._write_env_file(env_vars)
            
            logger.info(f".env 文件已更新: {self.env_file}")
            return True
            
        except Exception as e:
            logger.error(f"更新 .env 文件失败: {e}")
            return False
    
    def _update_env_for_provider(
        self, 
        env_vars: Dict[str, str], 
        provider_name: str, 
        provider_config: Dict[str, Any],
        is_primary: bool = True
    ):
        """更新特定提供商的环境变量"""
        api_key = provider_config.get("api_key")
        base_url = provider_config.get("base_url")
        model = provider_config.get("model")
        
        # 根据提供商类型设置环境变量
        if provider_name == "qwen":
            # Qwen 使用 OpenAI 兼容接口
            # 设置 OPENAI_API_KEY（Qwen 通过这个使用）
            if api_key:
                if is_primary:
                    env_vars["OPENAI_API_KEY"] = api_key
                # 也保存 Qwen 专用配置（用于测试框架）
                env_vars["QWEN_API_KEY"] = api_key
            # 注意：base_url 需要在代码中指定，因为 browser-use 的 ChatOpenAI 需要 base_url 参数
            # 这里我们保存配置，但实际使用时需要在代码中传递 base_url
            if base_url:
                env_vars["QWEN_BASE_URL"] = base_url
            if model:
                env_vars["QWEN_MODEL"] = model
            # 设置默认使用 qwen
            # 注意：browser-use 的 DEFAULT_LLM 需要 "provider_model" 格式
            # 对于 Qwen，由于使用 OpenAI 兼容接口，可以设置为 "openai_qwen_plus"
            # 但 browser-use 的 get_llm_by_name 可能不支持自动 base_url
            # 所以我们在测试框架中使用 LLMFactory 来创建 LLM 实例
            if is_primary:
                # 设置 DEFAULT_LLM（测试框架会优先使用这个）
                env_vars["DEFAULT_LLM"] = "qwen"
                # 设置 BROWSER_USE_LLM_MODEL（browser-use 可能使用这个）
                env_vars["BROWSER_USE_LLM_MODEL"] = model
        
        elif provider_name == "deepseek":
            if api_key:
                env_vars["DEEPSEEK_API_KEY"] = api_key
            if base_url:
                env_vars["DEEPSEEK_BASE_URL"] = base_url
            if model:
                env_vars["DEEPSEEK_MODEL"] = model
        
        elif provider_name == "openai":
            if api_key:
                # 如果不是主提供商，保存为备份
                if is_primary and "OPENAI_API_KEY" not in env_vars:
                    env_vars["OPENAI_API_KEY"] = api_key
                else:
                    env_vars["OPENAI_API_KEY_BACKUP"] = api_key
            if base_url:
                env_vars["OPENAI_BASE_URL"] = base_url
            if model:
                env_vars["OPENAI_MODEL"] = model
    
    def _read_env_file(self) -> Dict[str, str]:
        """读取 .env 文件"""
        env_vars = {}
        
        if self.env_file.exists():
            try:
                with open(self.env_file, 'r', encoding='utf-8') as f:
                    for line in f:
                        line = line.strip()
                        # 跳过空行和注释
                        if not line or line.startswith('#'):
                            continue
                        # 解析 KEY=VALUE 格式
                        if '=' in line:
                            key, value = line.split('=', 1)
                            key = key.strip()
                            value = value.strip()
                            # 移除引号
                            if value.startswith('"') and value.endswith('"'):
                                value = value[1:-1]
                            elif value.startswith("'") and value.endswith("'"):
                                value = value[1:-1]
                            env_vars[key] = value
            except Exception as e:
                logger.warning(f"读取 .env 文件失败: {e}")
        
        return env_vars
    
    def _write_env_file(self, env_vars: Dict[str, str]):
        """写入 .env 文件（参照 .env.example 的格式）"""
        # 确保目录存在
        self.env_file.parent.mkdir(parents=True, exist_ok=True)
        
        # 读取 .env.example 作为模板
        env_example_file = self.env_file.parent / ".env.example"
        template_lines = []
        if env_example_file.exists():
            try:
                with open(env_example_file, 'r', encoding='utf-8') as f:
                    template_lines = f.readlines()
            except Exception as e:
                logger.warning(f"读取 .env.example 失败: {e}")
        
        # 如果 .env 文件已存在，读取现有内容
        existing_lines = []
        existing_keys = set()
        if self.env_file.exists():
            try:
                with open(self.env_file, 'r', encoding='utf-8') as f:
                    existing_lines = f.readlines()
                    # 提取已存在的键
                    for line in existing_lines:
                        line_stripped = line.strip()
                        if '=' in line_stripped and not line_stripped.startswith('#'):
                            key = line_stripped.split('=', 1)[0].strip()
                            existing_keys.add(key)
            except Exception as e:
                logger.warning(f"读取现有 .env 文件失败: {e}")
        
        # 创建新的内容
        content = []
        written_keys = set()
        
        # 如果有模板，使用模板格式
        if template_lines:
            for line in template_lines:
                line_stripped = line.strip()
                
                # 保留注释和空行
                if not line_stripped or line_stripped.startswith('#'):
                    content.append(line)
                # 处理环境变量行
                elif '=' in line_stripped:
                    key = line_stripped.split('=', 1)[0].strip()
                    # 如果这个键需要更新，使用新值
                    if key in env_vars:
                        value = env_vars[key]
                        # 如果值为空，保持原样（可能是注释掉的）
                        if value:
                            content.append(f"{key}={value}\n")
                        else:
                            content.append(line)
                        written_keys.add(key)
                    # 如果键已存在且不在更新列表中，保留原值
                    elif key in existing_keys:
                        # 从现有文件中找到对应的行
                        for existing_line in existing_lines:
                            if existing_line.strip().startswith(f"{key}="):
                                content.append(existing_line)
                                break
                        else:
                            content.append(line)
                    # 否则保留模板中的格式（可能是注释掉的）
                    else:
                        content.append(line)
                else:
                    content.append(line)
        else:
            # 如果没有模板，使用现有文件或创建新文件
            if existing_lines:
                for line in existing_lines:
                    line_stripped = line.strip()
                    if not line_stripped or line_stripped.startswith('#'):
                        content.append(line)
                    elif '=' in line_stripped:
                        key = line_stripped.split('=', 1)[0].strip()
                        if key in env_vars:
                            value = env_vars[key]
                            content.append(f"{key}={value}\n")
                            written_keys.add(key)
                        else:
                            content.append(line)
                    else:
                        content.append(line)
        
        # 添加新的环境变量（不在模板中的）
        # 注意：QWEN_* 和 DEFAULT_LLM 应该在 Model Configuration 部分，不应该在这里添加
        # 如果它们不在模板中，说明模板需要更新
        for key, value in env_vars.items():
            if key not in written_keys and value:
                # 跳过已经在模板中但被注释掉的键（它们应该已经在正确位置了）
                if key.startswith("QWEN_") or key == "DEFAULT_LLM":
                    # 这些应该在 Model Configuration 部分，如果不在模板中，记录警告
                    logger.warning(f"配置项 {key} 不在 .env.example 模板中，请更新模板")
                else:
                    content.append(f"{key}={value}\n")
        
        # 写入文件
        with open(self.env_file, 'w', encoding='utf-8') as f:
            f.writelines(content)
    
    def get_env_value(self, key: str, default: Optional[str] = None) -> Optional[str]:
        """获取环境变量值（优先从 .env 文件，然后从系统环境变量）"""
        # 先读取 .env 文件
        env_vars = self._read_env_file()
        if key in env_vars:
            return env_vars[key]
        
        # 然后从系统环境变量读取
            return os.getenv(key, default)
    
    def _load_ai_config(self) -> Dict[str, Any]:
        """加载 AI 配置"""
        config_file = self.configs_dir / "ai_config.json"
        if not config_file.exists():
            logger.warning(f"AI 配置文件不存在: {config_file}")
            return {}
        
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
            return config
        except Exception as e:
            logger.error(f"加载 AI 配置失败: {e}")
            return {}

