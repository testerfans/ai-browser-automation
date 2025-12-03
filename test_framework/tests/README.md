# 测试框架端到端测试

## 环境准备

### 1. 运行测试环境设置脚本

```bash
cd /Users/wuyue/Documents/browser-use
python test_framework/test_setup.py
```

该脚本会自动：
- 检查 Python 版本（需要 3.11+）
- 检查 uv 工具
- 创建虚拟环境
- 安装依赖
- 安装测试依赖
- 验证 browser-use 可用性

### 2. 激活虚拟环境

```bash
source .venv/bin/activate
```

### 3. 运行测试

```bash
# 运行所有测试
pytest test_framework/tests/

# 运行特定测试
pytest test_framework/tests/test_e2e.py::TestE2E::test_natural_language_to_structured

# 运行测试并显示详细输出
pytest test_framework/tests/ -v

# 运行测试并显示覆盖率
pytest test_framework/tests/ --cov=test_framework --cov-report=html
```

## 测试说明

### 当前测试状态

- ✅ `test_natural_language_to_structured` - 测试自然语言到结构化用例的转换（无需浏览器）
- ⏸️ `test_structured_to_precise` - 需要浏览器环境，已跳过
- ⏸️ `test_execution` - 需要浏览器环境，已跳过
- ⏸️ `test_full_pipeline` - 需要完整配置，已跳过

### 启用浏览器测试

要启用需要浏览器的测试，需要：

1. 配置 `.env` 文件（包含 LLM API Key）
2. 确保 browser-use 已正确安装
3. 取消测试中的 `pytest.skip()` 调用

## 注意事项

- 测试需要有效的 LLM API Key（Qwen 或其他支持的模型）
- 浏览器测试需要 Chrome/Chromium 已安装
- 某些测试可能需要网络连接

