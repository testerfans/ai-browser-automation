"""
测试框架主执行入口
支持从配置文件启动，执行完整的测试流程 (v3.0 架构)
"""

import asyncio
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Any

import click
from loguru import logger

from test_framework.llm.base import BaseLLM
from test_framework.browser.actions import BrowserActions
from test_framework.browser import PlaywrightBrowserAdapter

from test_framework.models.test_case import NaturalLanguageCase
from test_framework.parser.natural_language_parser import NaturalLanguageParser
from test_framework.storage.case_storage import TestCaseStorage
from test_framework.report.generator import ReportGenerator
from test_framework.utils.config_loader import ConfigLoader
from test_framework.utils.llm_factory import LLMFactory

# v3.0 Core Engines
from test_framework.core.dom_processing_engine import DOMProcessingEngine
from test_framework.core.recognition_engine import RecognitionEngine
from test_framework.core.execution_engine import ExecutionEngine
from test_framework.core.assertion_engine import AssertionEngine
from test_framework.models.action import ActionType

# 配置日志
logger.remove()
logger.add(
    sys.stdout,
    level="INFO",
    format="<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
    colorize=True
)
logger.add(
    "test_framework.log",
    level="DEBUG",
    format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} - {message}",
    rotation="500 MB",
    retention="10 days",
    encoding="utf-8"
)


class TestFrameworkRunner:
    """测试框架执行器 (v3.0)"""
    
    def __init__(
        self,
        config_name: str,
        configs_dir: str | Path = "configs",
        cases_dir: str | Path = "cases",
        reports_dir: str | Path = "reports",
        headless: bool = True,
    ):
        self.config_name = config_name
        self.configs_dir = Path(configs_dir)
        self.cases_dir = Path(cases_dir)
        self.reports_dir = Path(reports_dir)
        self.headless = headless
        
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        
        self.config_loader = ConfigLoader(self.configs_dir)
        self.config = {}
        self.llm: BaseLLM | None = None
        self.browser: PlaywrightBrowserAdapter | None = None
        self.actions: BrowserActions | None = None
        self.storage: TestCaseStorage | None = None
        self.parser: NaturalLanguageParser | None = None
        self.report_generator: ReportGenerator | None = None
        self.execution_id: str = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        # v3.0 Engines
        self.dom_engine: DOMProcessingEngine | None = None
        self.recognition_engine: RecognitionEngine | None = None
        self.execution_engine: ExecutionEngine | None = None
        self.assertion_engine: AssertionEngine | None = None
    
    async def initialize(self) -> None:
        """初始化所有组件"""
        logger.info("=" * 60)
        logger.info("初始化测试框架 (v3.0)...")
        logger.info("=" * 60)
        
        # 1. 加载配置
        self.config = self.config_loader.load_test_config(self.config_name)
        if not self.config:
            raise ValueError(f"无法加载配置文件: {self.config_name}")
        
        logger.info(f"✅ 已加载配置文件: {self.config_name}")
        
        # 2. 创建 LLM
        llm_factory = LLMFactory()
        self.llm = llm_factory.create_llm()
        if not self.llm:
            raise RuntimeError("无法创建 LLM 实例")
        logger.info("✅ LLM 实例已创建")
        
        # 3. 启动浏览器
        browser_config = self.config.get('浏览器配置', {})
        window_size = browser_config.get('窗口大小', {'width': 1440, 'height': 900})
        config_headless = browser_config.get('无头模式', self.headless)
        actual_headless = self.headless if self.headless != True else config_headless
        
        global_config = self.config.get('全局配置', {})
        enable_highlight = global_config.get('元素高亮', True)
        enable_screenshots = global_config.get('执行截图', True)
        enable_trace = global_config.get('启用trace', False)
        enable_dom_recording = global_config.get('记录DOM', False)  # 是否记录每个步骤的DOM对象
        
        trace_dir = None
        if enable_trace:
            system_name = self.config.get('测试系统', {}).get('系统名称', '未知系统')
            trace_dir = self.reports_dir / system_name / self.execution_id / 'traces'
            trace_dir.mkdir(parents=True, exist_ok=True)
        
        self.browser = PlaywrightBrowserAdapter(
            headless=actual_headless,
            window_size=window_size,
            highlight_elements=enable_highlight,
            wait_for_network_idle=True,
            enable_screenshots=enable_screenshots,
            enable_trace=enable_trace,
            trace_dir=trace_dir
        )
        await self.browser.start()
        logger.info(f"✅ Playwright 浏览器已启动")
        
        # 保存配置到实例变量（用于后续使用）
        self.enable_dom_recording = enable_dom_recording
        
        # 4. 初始化 v3.0 引擎
        from test_framework.components.base import CustomComponentLibrary
        component_library = CustomComponentLibrary()
        
        # 从配置读取是否启用元素高亮
        highlight_elements = self.config.get('全局配置', {}).get('元素高亮', True)
        
        self.dom_engine = DOMProcessingEngine(
            component_library=component_library,
            llm=self.llm,
            highlight_elements=highlight_elements
        )
        self.recognition_engine = RecognitionEngine(llm=self.llm)
        self.assertion_engine = AssertionEngine()
        
        # 执行引擎（稍后设置其他引擎引用）
        self.execution_engine = ExecutionEngine(
            browser=self.browser,
            highlight_elements=highlight_elements,
            enable_dom_recording=enable_dom_recording,
            enable_screenshots=enable_screenshots
        )
        
        logger.info("✅ v3.0 核心引擎已初始化 (DOM, Recognition, Execution, Assertion)")
        
        # 5. 其他组件
        self.actions = BrowserActions(self.browser)
        self.storage = TestCaseStorage()
        self.parser = NaturalLanguageParser(llm=self.llm)
        
        system_name = self.config.get('测试系统', {}).get('系统名称', 'default_system')
        self.report_generator = ReportGenerator(
            output_dir=str(self.reports_dir),
            system_name=system_name,
            execution_id=self.execution_id
        )
        
        # 更新执行引擎的引用（用于用例执行）
        if self.execution_engine:
            self.execution_engine.dom_engine = self.dom_engine
            self.execution_engine.recognition_engine = self.recognition_engine
            self.execution_engine.assertion_engine = self.assertion_engine
            self.execution_engine.report_generator = self.report_generator
        
        # 配置日志文件
        log_dir = self.reports_dir / system_name / self.execution_id / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_file = log_dir / f"execution_{self.execution_id}.log"
        file_handler = logging.FileHandler(log_file, encoding='utf-8')
        file_handler.setFormatter(logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s'))
        logging.getLogger().addHandler(file_handler)
        
        logger.info("初始化完成！")

    def find_test_files(self) -> List[Path]:
        test_config = self.config.get("测试用例执行", {})
        test_files = test_config.get("测试文件", [])
        found_files = []
        for file_name in test_files:
            potential_path = self.cases_dir / file_name
            if potential_path.exists():
                found_files.append(potential_path)
            else:
                for path in self.cases_dir.rglob(file_name):
                    found_files.append(path)
                    break
        return found_files

    async def parse_excel_cases(self, excel_file: Path) -> List[NaturalLanguageCase]:
        logger.info(f"📄 解析 Excel: {excel_file}")
        return await self.parser.parse_excel(excel_file)

    async def process_case(self, natural_case: NaturalLanguageCase, case_index: int, total_cases: int) -> Dict[str, Any]:
        """处理单个测试用例（委托给ExecutionEngine）"""
        logger.info(f"\n{'='*60}\n处理用例 [{case_index + 1}/{total_cases}]: {natural_case.name}\n{'='*60}")
        
        page = await self.browser.get_current_page()
        if not page:
            logger.error("无法获取当前页面")
            return {"status": "error", "error": "No page available"}
        
        # 使用执行引擎执行用例
        if not self.execution_engine:
            raise RuntimeError("执行引擎未初始化")
        
        return await self.execution_engine.execute_case(natural_case, page)

    async def run(self):
        try:
            await self.initialize()
            test_files = self.find_test_files()
            if not test_files:
                logger.error("未找到测试文件")
                return

            all_cases = []
            for f in test_files:
                all_cases.extend(await self.parse_excel_cases(f))
            
            if not all_cases:
                logger.error("无测试用例")
                return

            # 基础导航（仅首次导航，如果用例需要导航会在步骤中写明）
            base_url = self.config.get("URL")
            if base_url:
                logger.info(f"🌐 初始导航到基础 URL: {base_url}")
                await self.browser.navigate_to(base_url)
                await asyncio.sleep(2)

            results = []
            for i, case in enumerate(all_cases):
                result = await self.process_case(case, i, len(all_cases))
                results.append(result)

            # 简单统计
            passed = sum(1 for r in results if r['status'] == 'passed')
            failed = sum(1 for r in results if r['status'] == 'failed')
            logger.info(f"\n测试完成: 总数 {len(results)}, 通过 {passed}, 失败 {failed}")
            
            # 生成汇总报告
            if self.report_generator:
                try:
                    from test_framework.models.execution_result import TestResult
                    test_results = [r.get('test_result') for r in results if r.get('test_result')]
                    if test_results:
                        await self.report_generator.generate_aggregate_report(
                            test_results,
                            system_name=self.config.get('测试系统', {}).get('系统名称', '未知系统'),
                            execution_id=self.execution_id
                        )
                        logger.info(f"✅ 汇总报告已生成: {self.report_generator.output_dir / 'index.html'}")
                except Exception as e:
                    logger.warning(f"生成汇总报告失败: {e}")
            
        finally:
            if self.browser:
                await self.browser.close()

@click.group()
@click.version_option(version="1.0.0", prog_name="AI Browser Automation Framework")
def cli():
    """AI浏览器自动化测试框架 CLI"""
    pass

@cli.command()
@click.argument("config", type=str)
@click.option("--configs-dir", type=click.Path(exists=True), default="configs", help="配置文件目录")
@click.option("--cases-dir", type=click.Path(exists=True), default="cases", help="测试用例目录")
@click.option("--reports-dir", type=click.Path(), default="reports", help="报告输出目录")
@click.option("--headless/--no-headless", default=True, help="是否使用无头模式")
@click.option("--log-level", type=click.Choice(["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"], case_sensitive=False), default="INFO", help="日志级别")
def run(config, configs_dir, cases_dir, reports_dir, headless, log_level):
    """执行测试用例
    
    参数:
        config: 配置文件名
    """
    # 更新日志级别
    logger.remove()
    logger.add(
        sys.stdout,
        level=log_level,
        format="<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | <level>{level: <8}</level> | <cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> - <level>{message}</level>",
        colorize=True
    )
    logger.add(
        "test_framework.log",
        level="DEBUG",
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} - {message}",
        rotation="500 MB",
        retention="10 days",
        encoding="utf-8"
    )
    
    runner = TestFrameworkRunner(
        config_name=config,
        configs_dir=configs_dir,
        cases_dir=cases_dir,
        reports_dir=reports_dir,
        headless=headless
    )
    
    try:
        asyncio.run(runner.run())
    except KeyboardInterrupt:
        logger.info("测试被中断")
        sys.exit(0)
    except Exception as e:
        logger.error(f"致命错误: {e}")
        sys.exit(1)

@cli.command()
@click.argument("excel_file", type=click.Path(exists=True))
@click.option("--output", type=click.Path(), default="parsed_cases.json", help="解析结果输出文件")
def parse(excel_file, output):
    """解析Excel测试用例
    
    参数:
        excel_file: Excel测试用例文件
    """
    logger.info(f"解析Excel测试用例: {excel_file}")
    
    # 这里可以实现解析Excel用例的功能
    from test_framework.parser.natural_language_parser import NaturalLanguageParser
    from test_framework.llm.providers.openai import OpenAILLM
    
    try:
        # 创建LLM实例
        llm = OpenAILLM()
        parser = NaturalLanguageParser(llm=llm)
        
        # 异步解析Excel文件
        async def main():
            cases = await parser.parse_excel(Path(excel_file))
            
            # 保存解析结果
            import json
            from test_framework.models.test_case import NaturalLanguageCase
            
            # 将测试用例转换为字典
            cases_dict = [case.model_dump() for case in cases]
            
            with open(output, "w", encoding="utf-8") as f:
                json.dump(cases_dict, f, ensure_ascii=False, indent=2)
            
            logger.info(f"✅ 解析完成，结果保存到: {output}")
            logger.info(f"解析到 {len(cases)} 个测试用例")
        
        asyncio.run(main())
    except Exception as e:
        logger.error(f"解析失败: {e}")
        sys.exit(1)

@cli.command()
@click.argument("config", type=str)
@click.option("--configs-dir", type=click.Path(exists=True), default="configs", help="配置文件目录")
def validate(config, configs_dir):
    """验证配置文件
    
    参数:
        config: 配置文件名
    """
    logger.info(f"验证配置文件: {config}")
    
    from test_framework.utils.config_loader import ConfigLoader
    
    try:
        config_loader = ConfigLoader(configs_dir)
        loaded_config = config_loader.load_test_config(config)
        
        if loaded_config:
            logger.info("✅ 配置文件验证通过")
            logger.info(f"系统名称: {loaded_config.get('测试系统', {}).get('系统名称', '未知')}")
            logger.info(f"URL: {loaded_config.get('URL', '未配置')}")
            logger.info(f"测试文件数量: {len(loaded_config.get('测试用例执行', {}).get('测试文件', []))}")
        else:
            logger.error("❌ 配置文件验证失败")
            sys.exit(1)
    except Exception as e:
        logger.error(f"验证失败: {e}")
        sys.exit(1)

if __name__ == "__main__":
    cli()

