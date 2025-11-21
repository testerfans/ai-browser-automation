# 工具模块说明

## 配置管理工具

### ConfigLoader
从 `configs/` 目录读取配置文件。

### EnvManager
管理 `.env` 文件，从 `configs/ai_config.json` 读取配置并更新到 `.env` 文件。

**重要**：`.env` 文件的生成会参照 `.env.example` 的格式：
- 保留所有注释和说明
- 保留分组结构
- 只更新需要配置的值

### LLMFactory
根据配置创建 LLM 实例，优先使用 qwen 模型。

## 使用方法

### 更新 .env 文件

```bash
python test_framework/utils/update_env.py
```

### 在代码中使用

```python
from test_framework.utils import ConfigLoader, EnvManager, LLMFactory

# 加载配置
loader = ConfigLoader(configs_dir="configs")
ai_config = loader.load_ai_config()

# 更新 .env 文件（参照 .env.example）
manager = EnvManager(env_file=".env", configs_dir="configs")
manager.update_env_from_config(priority_provider="qwen")

# 创建 LLM
factory = LLMFactory(configs_dir="configs")
llm = factory.create_default_llm()  # 优先使用 qwen
```

