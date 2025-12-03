# UI 自动化测试框架

基于 browser-use 构建的自然语言驱动 UI 自动化测试框架。

## 项目结构

```
test_framework/
├── __init__.py              # 包初始化
├── parser/                  # 阶段一：自然语言用例解析
│   ├── natural_language_parser.py
│   ├── data_generator.py
│   └── variable_resolver.py
├── generator/               # 阶段二：精准用例生成
│   ├── precise_case_generator.py
│   └── element_matcher.py
├── executor/                # 阶段三：分层执行
│   ├── layered_executor.py
│   └── execution_strategy.py
├── storage/                 # 阶段四：用例存储
│   ├── case_storage.py
│   └── similarity_matcher.py
├── models/                  # 数据模型
│   ├── test_case.py
│   └── execution_result.py
└── utils/                   # 工具函数
```

## 核心特性

- ✅ **完全自然语言用例**：业务人员可直接编写，无需技术背景
- ✅ **变量支持**：支持 `${var}` 变量引用和内置数据生成函数
- ✅ **四阶段转换**：自然语言 → 结构化 → 精准 → 执行
- ✅ **智能执行策略**：精准用例优先，AI 辅助降级
- ✅ **用例存储与自学习**：保存转换关系，持续优化

## 快速开始

```python
from test_framework import (
    NaturalLanguageParser,
    PreciseCaseGenerator,
    LayeredExecutor,
    TestCaseStorage,
)
from browser_use import Browser, Tools, ChatBrowserUse

# 初始化
browser = Browser()
await browser.start()

tools = Tools()
llm = ChatBrowserUse()
storage = TestCaseStorage()

# 阶段一：解析自然语言用例
parser = NaturalLanguageParser(llm=llm)
natural_case = NaturalLanguageCase(
    name="登录测试",
    steps=["访问 https://example.com/login", "输入用户名 testuser", "点击登录按钮"]
)
structured_case = await parser.parse_to_structured(natural_case)

# 阶段二：生成精准用例
generator = PreciseCaseGenerator(browser=browser, llm=llm)
precise_case = await generator.generate_precise_case(structured_case)

# 阶段三：执行测试
executor = LayeredExecutor(browser=browser, tools=tools, llm=llm, storage=storage)
result = await executor.execute(precise_case)

# 阶段四：保存用例关系
storage.save_case_relationship(natural_case, structured_case, precise_case)
```

## 依赖

- browser-use >= 1.0.0
- pydantic >= 2.0.0
- pandas (用于 Excel 解析，可选)

## 开发规范

- 不修改 `browser_use/` 核心代码
- 只使用 browser-use 的公共 API
- 遵循四阶段架构设计
- 保持代码独立性和可维护性

详见 `docs/开发规范与检查清单.md`

## 文档

完整文档位于 `test_framework/docs/` 目录：
- `需求分析与可行性报告.md` - 完整需求分析
- `外部开发可行性评估.md` - 外部开发评估
- `开发规范与检查清单.md` - 开发规范
- `项目结构说明.md` - 项目结构说明

