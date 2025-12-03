"""
测试报告生成器
生成 HTML 和 JSON 格式的测试报告
"""

import json
import logging
import base64
from pathlib import Path
from typing import Optional, Dict, Any, List
from datetime import datetime

from test_framework.models.execution_result import TestResult, StepResult, ExecutionStatus
from test_framework.models.test_case import (
    NaturalLanguageCase,
    StructuredTestCase,
    PreciseTestCase,
)

logger = logging.getLogger(__name__)


class ReportGenerator:
    """测试报告生成器"""
    
    def __init__(
        self, 
        output_dir: str | Path = "test_reports",
        system_name: Optional[str] = None,
        execution_id: Optional[str] = None
    ):
        """
        初始化报告生成器
        
        Args:
            output_dir: 报告输出根目录
            system_name: 系统名称（用于创建子目录）
            execution_id: 执行 ID（用于创建执行批次子目录）
        """
        base_output_dir = Path(output_dir)
        
        # 如果提供了系统名称和执行ID，创建层级目录结构
        if system_name and execution_id:
            self.output_dir = base_output_dir / system_name / execution_id
        elif system_name:
            # 只有系统名称，使用时间戳作为执行ID
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            self.output_dir = base_output_dir / system_name / timestamp
        else:
            # 没有系统名称，直接使用根目录
            self.output_dir = base_output_dir
        
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 创建子目录结构
        self.static_dir = self.output_dir / "static"
        self.cases_dir = self.output_dir / "cases"
        self.logs_dir = self.output_dir / "logs"
        self.screenshots_dir = self.output_dir / "screenshots"
        self.doms_dir = self.output_dir / "doms"
        
        self.static_dir.mkdir(parents=True, exist_ok=True)
        self.cases_dir.mkdir(parents=True, exist_ok=True)
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)
        self.doms_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(f"报告将保存到: {self.output_dir}")
    
    async def save_case_data(
        self,
        test_result: TestResult,
        natural_case: Optional[NaturalLanguageCase] = None,
        structured_case: Optional[StructuredTestCase] = None,
        precise_case: Optional[PreciseTestCase] = None,
        browser_screenshots: Optional[List[str]] = None,
        console_messages: Optional[List[Dict[str, Any]]] = None,
        network_errors: Optional[List[Dict[str, Any]]] = None,
        trace_path: Optional[Path] = None,
    ) -> str:
        """
        保存用例数据到 JSON 文件
        
        Args:
            test_result: 测试结果
            natural_case: 自然语言用例（可选）
            structured_case: 结构化用例（可选）
            precise_case: 精准用例（可选）
            browser_screenshots: 浏览器截图（base64 列表，可选）
            console_messages: Console 消息列表（可选）
            network_errors: 网络错误列表（可选）
            trace_path: Trace 文件路径（可选）
            
        Returns:
            JSON 文件路径
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        case_name_safe = self._sanitize_filename(test_result.test_case_name)
        report_prefix = f"{case_name_safe}_{timestamp}"
        
        # 保存截图
        screenshot_paths = []
        if browser_screenshots:
            for i, screenshot_b64 in enumerate(browser_screenshots):
                screenshot_path = self.screenshots_dir / f"{report_prefix}_screenshot_{i+1}.png"
                try:
                    screenshot_data = base64.b64decode(screenshot_b64)
                    screenshot_path.write_bytes(screenshot_data)
                    screenshot_paths.append(str(screenshot_path.relative_to(self.output_dir)))
                except Exception as e:
                    logger.warning(f"保存截图失败: {e}")
        
        # 更新测试结果中的截图路径（使用相对路径，确保报告能正确显示）
        for i, step_result in enumerate(test_result.steps):
            if i < len(screenshot_paths):
                # 确保路径是相对于报告根目录的相对路径
                screenshot_path = screenshot_paths[i]
                # 如果路径已经是相对路径，直接使用；否则转换为相对路径
                if not screenshot_path.startswith('screenshots/'):
                    screenshot_path = f"screenshots/{Path(screenshot_path).name}"
                step_result.screenshot_path = screenshot_path
                logger.debug(f"步骤 {i+1} 截图路径: {step_result.screenshot_path}")
        
        # 分析 trace 数据（如果提供）
        trace_analysis = None
        if console_messages or network_errors or trace_path:
            from test_framework.analyzer.trace_analyzer import TraceAnalyzer
            trace_analyzer = TraceAnalyzer()
            trace_analysis = trace_analyzer.analyze_trace(
                console_messages or [],
                network_errors or [],
                trace_path
            )
            logger.debug(f"Trace 分析: {trace_analysis.get('overall_summary', 'N/A')}")
        
        # 生成 JSON 报告并保存到 cases/ 目录
        json_filename = f"{report_prefix}.json"
        json_path = self.cases_dir / json_filename
        json_data = self._generate_json_report(
            test_result, natural_case, structured_case, precise_case, screenshot_paths, trace_analysis
        )
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(json_data, f, ensure_ascii=False, indent=2)
        
        logger.info(f"用例数据已保存: {json_path}")
        
        # 返回相对于 output_dir 的相对路径
        relative_path = f"cases/{json_filename}"
        return relative_path
    
    def _generate_json_report(
        self,
        test_result: TestResult,
        natural_case: Optional[NaturalLanguageCase],
        structured_case: Optional[StructuredTestCase],
        precise_case: Optional[PreciseTestCase],
        screenshot_paths: List[str],
        trace_analysis: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """生成 JSON 报告"""
        report = {
            "test_case_name": test_result.test_case_name,
            "status": test_result.status.value,
            "duration": test_result.duration,
            "start_time": test_result.start_time.isoformat() if test_result.start_time else None,
            "end_time": test_result.end_time.isoformat() if test_result.end_time else None,
            "error_message": test_result.error_message,
            "variables_used": test_result.variables_used,
            "steps": [step.to_dict() for step in test_result.steps],
            "screenshots": screenshot_paths,
            "case_conversion": {},
        }
        
        # 添加用例转换信息
        if natural_case:
            report["case_conversion"]["natural_language"] = natural_case.to_dict()
        if structured_case:
            report["case_conversion"]["structured"] = structured_case.to_dict()
        if precise_case:
            report["case_conversion"]["precise"] = precise_case.to_dict()
            report["case_conversion"]["avg_confidence"] = precise_case.avg_confidence
        
        # 添加 trace 分析结果
        if trace_analysis:
            report["trace_analysis"] = trace_analysis
        
        return report
    
    def _generate_html_report(
        self,
        test_result: TestResult,
        natural_case: Optional[NaturalLanguageCase],
        structured_case: Optional[StructuredTestCase],
        precise_case: Optional[PreciseTestCase],
        screenshot_paths: List[str],
        trace_analysis: Optional[Dict[str, Any]] = None,
    ) -> str:
        """生成 HTML 报告"""
        status_color = {
            ExecutionStatus.PASSED: "#28a745",
            ExecutionStatus.FAILED: "#dc3545",
            ExecutionStatus.ERROR: "#dc3545",
            ExecutionStatus.RUNNING: "#ffc107",
            ExecutionStatus.PENDING: "#6c757d",
        }.get(test_result.status, "#6c757d")
        
        status_icon = {
            ExecutionStatus.PASSED: "✅",
            ExecutionStatus.FAILED: "❌",
            ExecutionStatus.ERROR: "⚠️",
            ExecutionStatus.RUNNING: "⏳",
            ExecutionStatus.PENDING: "⏸️",
        }.get(test_result.status, "❓")
        
        html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>测试报告 - {test_result.test_case_name}</title>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
            line-height: 1.6;
            color: #333;
            background: #f5f5f5;
            padding: 20px;
        }}
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 8px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            padding: 30px;
        }}
        .header {{
            border-bottom: 2px solid #e0e0e0;
            padding-bottom: 20px;
            margin-bottom: 30px;
        }}
        .header h1 {{
            font-size: 28px;
            color: #2c3e50;
            margin-bottom: 10px;
        }}
        .status-badge {{
            display: inline-block;
            padding: 6px 12px;
            border-radius: 4px;
            font-weight: bold;
            background: {status_color};
            color: white;
            font-size: 14px;
        }}
        .summary {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 20px;
            margin: 30px 0;
        }}
        .summary-card {{
            background: #f8f9fa;
            padding: 20px;
            border-radius: 6px;
            border-left: 4px solid #007bff;
        }}
        .summary-card h3 {{
            font-size: 14px;
            color: #6c757d;
            margin-bottom: 10px;
        }}
        .summary-card .value {{
            font-size: 24px;
            font-weight: bold;
            color: #2c3e50;
        }}
        .steps-section {{
            margin: 30px 0;
        }}
        .steps-section h2 {{
            font-size: 20px;
            color: #2c3e50;
            margin-bottom: 20px;
            padding-bottom: 10px;
            border-bottom: 2px solid #e0e0e0;
        }}
        .step-card {{
            background: #f8f9fa;
            border-radius: 6px;
            padding: 20px;
            margin-bottom: 15px;
            border-left: 4px solid #007bff;
        }}
        .step-card.failed {{
            border-left-color: #dc3545;
            background: #fff5f5;
        }}
        .step-card.passed {{
            border-left-color: #28a745;
            background: #f0fff4;
        }}
        .step-header {{
            display: flex;
            justify-content: space-between;
            align-items: center;
            margin-bottom: 10px;
        }}
        .step-number {{
            font-weight: bold;
            color: #007bff;
        }}
        .step-action {{
            font-size: 16px;
            font-weight: 500;
            color: #2c3e50;
        }}
        .step-details {{
            color: #6c757d;
            font-size: 14px;
            margin-top: 10px;
        }}
        .step-error {{
            color: #dc3545;
            background: #fff5f5;
            padding: 10px;
            border-radius: 4px;
            margin-top: 10px;
            font-family: monospace;
            font-size: 13px;
        }}
        .screenshot {{
            margin-top: 10px;
        }}
        .screenshot img {{
            max-width: 100%;
            border-radius: 4px;
            box-shadow: 0 2px 8px rgba(0,0,0,0.1);
        }}
        .case-conversion {{
            margin: 30px 0;
            background: #f8f9fa;
            padding: 20px;
            border-radius: 6px;
        }}
        .case-conversion h2 {{
            font-size: 20px;
            color: #2c3e50;
            margin-bottom: 15px;
        }}
        .conversion-stage {{
            margin-bottom: 20px;
            padding: 15px;
            background: white;
            border-radius: 4px;
        }}
        .conversion-stage h3 {{
            font-size: 16px;
            color: #007bff;
            margin-bottom: 10px;
        }}
        .conversion-stage pre {{
            background: #2c3e50;
            color: #ecf0f1;
            padding: 15px;
            border-radius: 4px;
            overflow-x: auto;
            font-size: 13px;
        }}
        .trace-analysis {{
            margin: 30px 0;
            background: #f8f9fa;
            padding: 20px;
            border-radius: 6px;
        }}
        .trace-analysis h2 {{
            font-size: 20px;
            color: #2c3e50;
            margin-bottom: 15px;
        }}
        .trace-analysis h3 {{
            font-size: 16px;
            color: #007bff;
            margin: 15px 0 10px 0;
        }}
        .trace-analysis h4 {{
            font-size: 14px;
            color: #6c757d;
            margin: 10px 0 5px 0;
        }}
        .trace-analysis details {{
            margin: 10px 0;
            padding: 10px;
            background: white;
            border-radius: 4px;
        }}
        .trace-analysis summary {{
            cursor: pointer;
            font-weight: bold;
            color: #007bff;
            padding: 5px;
        }}
        .trace-analysis summary:hover {{
            background: #f0f0f0;
        }}
        .trace-analysis ul {{
            list-style-type: none;
            padding-left: 0;
        }}
        .trace-analysis li {{
            padding: 8px;
            margin: 5px 0;
            background: #f8f9fa;
            border-radius: 4px;
            border-left: 3px solid #dc3545;
        }}
        .trace-analysis code {{
            background: #2c3e50;
            color: #ecf0f1;
            padding: 2px 6px;
            border-radius: 3px;
            font-size: 12px;
        }}
        .footer {{
            margin-top: 40px;
            padding-top: 20px;
            border-top: 2px solid #e0e0e0;
            text-align: center;
            color: #6c757d;
            font-size: 14px;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>{status_icon} {test_result.test_case_name}</h1>
            <span class="status-badge">{test_result.status.value.upper()}</span>
        </div>
        
        <div class="summary">
            <div class="summary-card">
                <h3>执行状态</h3>
                <div class="value">{test_result.status.value}</div>
            </div>
            <div class="summary-card">
                <h3>总耗时</h3>
                <div class="value">{test_result.duration:.2f}s</div>
            </div>
            <div class="summary-card">
                <h3>步骤总数</h3>
                <div class="value">{len(test_result.steps)}</div>
            </div>
            <div class="summary-card">
                <h3>通过步骤</h3>
                <div class="value">{sum(1 for s in test_result.steps if s.status == ExecutionStatus.PASSED)}</div>
            </div>
            <div class="summary-card">
                <h3>失败步骤</h3>
                <div class="value">{sum(1 for s in test_result.steps if s.status == ExecutionStatus.FAILED)}</div>
            </div>
        </div>
        
        {self._generate_steps_html(test_result.steps)}
        
        {self._generate_trace_analysis_html(trace_analysis) if trace_analysis else ''}
        
        {self._generate_case_conversion_html(natural_case, structured_case, precise_case)}
        
        <div class="footer">
            <p>报告生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
        </div>
    </div>
</body>
</html>"""
        return html
    
    def _generate_steps_html(self, steps: List[StepResult]) -> str:
        """生成步骤 HTML"""
        if not steps:
            return ""
        
        steps_html = '<div class="steps-section"><h2>执行步骤</h2>'
        
        for step in steps:
            status_class = "failed" if step.status == ExecutionStatus.FAILED else "passed" if step.status == ExecutionStatus.PASSED else ""
            screenshot_html = ""
            
            if step.screenshot_path:
                screenshot_html = f'''
                <div class="screenshot">
                    <img src="{step.screenshot_path}" alt="步骤 {step.step_number} 截图">
                </div>'''
            
            error_html = ""
            if step.error_message:
                error_html = f'<div class="step-error">{step.error_message}</div>'
            
            steps_html += f'''
            <div class="step-card {status_class}">
                <div class="step-header">
                    <span class="step-number">步骤 {step.step_number}</span>
                    <span class="step-action">{step.action}</span>
                </div>
                <div class="step-details">
                    <p><strong>元素:</strong> {step.element_name or "N/A"}</p>
                    <p><strong>状态:</strong> {step.status.value}</p>
                    <p><strong>耗时:</strong> {step.duration:.2f}s</p>
                    {f'<p><strong>实际值:</strong> {step.actual_value}</p>' if step.actual_value else ''}
                </div>
                {error_html}
                {screenshot_html}
            </div>'''
        
        steps_html += '</div>'
        return steps_html
    
    def _generate_trace_analysis_html(self, trace_analysis: Dict[str, Any]) -> str:
        """生成 Trace 分析 HTML"""
        from test_framework.analyzer.trace_analyzer import TraceAnalyzer
        
        analyzer = TraceAnalyzer()
        trace_html = analyzer.generate_trace_report_html(trace_analysis)
        return trace_html
    
    def _generate_case_conversion_html(
        self,
        natural_case: Optional[NaturalLanguageCase],
        structured_case: Optional[StructuredTestCase],
        precise_case: Optional[PreciseTestCase],
    ) -> str:
        """生成用例转换过程 HTML"""
        if not (natural_case or structured_case or precise_case):
            return ""
        
        html = '<div class="case-conversion"><h2>用例转换过程</h2>'
        
        if natural_case:
            html += f'''
            <div class="conversion-stage">
                <h3>阶段一：自然语言用例</h3>
                <pre>{json.dumps(natural_case.to_dict(), ensure_ascii=False, indent=2)}</pre>
            </div>'''
        
        if structured_case:
            html += f'''
            <div class="conversion-stage">
                <h3>阶段二：结构化用例</h3>
                <pre>{json.dumps(structured_case.to_dict(), ensure_ascii=False, indent=2)}</pre>
            </div>'''
        
        if precise_case:
            html += f'''
            <div class="conversion-stage">
                <h3>阶段三：精准用例</h3>
                <pre>{json.dumps(precise_case.to_dict(), ensure_ascii=False, indent=2)}</pre>
                <p><strong>平均可信度:</strong> {precise_case.avg_confidence:.2f}</p>
            </div>'''
        
        html += '</div>'
        return html
    
    def _sanitize_filename(self, filename: str) -> str:
        """清理文件名，移除非法字符"""
        import re
        # 移除或替换非法字符
        filename = re.sub(r'[<>:"/\\|?*]', '_', filename)
        # 限制长度
        if len(filename) > 100:
            filename = filename[:100]
        return filename
    
    async def generate_aggregate_report(
        self,
        test_results: List[TestResult],
        system_name: str = "测试系统",
        execution_id: str = "",
    ) -> tuple[str, str]:
        """
        生成聚合测试报告（汇总所有用例）
        
        Args:
            test_results: 测试结果列表
            system_name: 系统名称
            execution_id: 执行ID
            
        Returns:
            (HTML报告路径, JSON报告路径)
        """
        # 统计数据
        total = len(test_results)
        passed = sum(1 for r in test_results if r.status == ExecutionStatus.PASSED)
        failed = sum(1 for r in test_results if r.status == ExecutionStatus.FAILED)
        error = sum(1 for r in test_results if r.status == ExecutionStatus.ERROR)
        skipped = sum(1 for r in test_results if r.status == ExecutionStatus.SKIPPED)
        success_rate = (passed / total * 100) if total > 0 else 0
        
        # 计算总耗时
        total_duration = sum(r.duration for r in test_results if r.duration)
        
        # 读取所有用例的完整 JSON 数据
        cases_data = []
        for result in test_results:
            if result.json_report_path:
                json_file = self.output_dir / result.json_report_path
                if json_file.exists():
                    try:
                        with open(json_file, 'r', encoding='utf-8') as f:
                            case_data = json.load(f)
                            cases_data.append(case_data)
                    except Exception as e:
                        logger.warning(f"读取用例数据失败: {json_file}, {e}")
        
        # 生成 HTML 聚合报告（内联所有数据）
        html_report = self._generate_aggregate_html_with_data(
            test_results=test_results,
            cases_data=cases_data,
            system_name=system_name,
            execution_id=execution_id,
            total=total,
            passed=passed,
            failed=failed,
            error=error,
            skipped=skipped,
            success_rate=success_rate,
            total_duration=total_duration,
        )
        
        # 保存 HTML 报告到根目录
        html_path = self.output_dir / "index.html"
        html_path.write_text(html_report, encoding='utf-8')
        
        # 生成 JSON 聚合报告
        json_report = {
            "system_name": system_name,
            "execution_id": execution_id,
            "execution_time": datetime.now().isoformat(),
            "summary": {
                "total": total,
                "passed": passed,
                "failed": failed,
                "error": error,
                "skipped": skipped,
                "success_rate": success_rate,
                "total_duration": total_duration,
            },
            "test_results": [
                {
                    "name": r.test_case_name,
                    "status": r.status.value,
                    "duration": r.duration,
                    "steps_count": len(r.steps) if r.steps else 0,
                    "error_message": r.error_message,
                    "start_time": r.start_time.isoformat() if r.start_time else None,
                    "end_time": r.end_time.isoformat() if r.end_time else None,
                }
                for r in test_results
            ],
        }
        
        # 保存 JSON 聚合报告到 logs/ 目录
        json_filename = f"aggregate_summary_{execution_id}.json"
        json_path = self.logs_dir / json_filename
        json_path.write_text(json.dumps(json_report, ensure_ascii=False, indent=2), encoding='utf-8')
        
        logger.info(f"聚合报告已生成: {html_path}, {json_path}")
        return str(html_path), str(json_path)
    
    def _generate_aggregate_html_with_data(
        self,
        test_results: List[TestResult],
        cases_data: List[Dict[str, Any]],
        system_name: str,
        execution_id: str,
        total: int,
        passed: int,
        failed: int,
        error: int,
        skipped: int,
        success_rate: float,
        total_duration: float,
    ) -> str:
        """生成聚合 HTML 报告（内联所有数据）"""
        from .template import get_report_html_template, get_custom_css, get_custom_js
        
        # 生成用例列表HTML
        test_cases_html = ""
        for i, result in enumerate(test_results):
            status_class = {
                ExecutionStatus.PASSED: "success",
                ExecutionStatus.FAILED: "danger",
                ExecutionStatus.ERROR: "warning",
                ExecutionStatus.SKIPPED: "secondary",
            }.get(result.status, "secondary")
            
            status_text = {
                ExecutionStatus.PASSED: "✅ 通过",
                ExecutionStatus.FAILED: "❌ 失败",
                ExecutionStatus.ERROR: "⚠️ 错误",
                ExecutionStatus.SKIPPED: "⏭️ 跳过",
            }.get(result.status, "未知")
            
            duration_str = f"{result.duration:.2f}秒" if result.duration else "N/A"
            
            test_cases_html += f"""
            <tr>
                <td>{i + 1}</td>
                <td>{result.test_case_name}</td>
                <td><span class="badge bg-{status_class}">{status_text}</span></td>
                <td>{duration_str}</td>
                <td>{len(result.steps) if result.steps else 0}</td>
                <td>
                    <button class="btn btn-sm btn-primary view-detail" data-case-index="{i}">
                        <i class="fas fa-eye"></i> 查看详情
                    </button>
                </td>
            </tr>
"""
            if result.error_message:
                test_cases_html += f"""
            <tr><td colspan="6">
            <div class="alert alert-danger mt-2">
                <strong><i class="fas fa-exclamation-circle"></i> 错误信息：</strong>{result.error_message}
            </div>
            </td></tr>
"""
        
        # 获取模板
        template = get_report_html_template()
        custom_css = get_custom_css()
        custom_js = get_custom_js()
        
        # 填充数据
        success_rate_class = 'text-success' if success_rate >= 80 else 'text-warning' if success_rate >= 60 else 'text-danger'
        
        html = template.format(
            system_name=system_name,
            execution_id=execution_id,
            execution_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            total=total,
            passed=passed,
            failed=failed,
            error=error,
            skipped=skipped,
            success_rate=success_rate,
            success_rate_class=success_rate_class,
            total_duration=total_duration,
            generation_time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            test_cases_html=test_cases_html,
            cases_data_json=json.dumps(cases_data, ensure_ascii=False, indent=2),
            custom_css=custom_css,
            custom_js=custom_js,
        )
        
        return html
    
    def _generate_aggregate_html(
        self,
        test_results: List[TestResult],
        system_name: str,
        execution_id: str,
        total: int,
        passed: int,
        failed: int,
        error: int,
        skipped: int,
        success_rate: float,
        total_duration: float,
    ) -> str:
        """生成聚合 HTML 报告（旧版本，保留用于兼容）"""
        # 生成用例列表
        test_cases_html = ""
        for i, result in enumerate(test_results, 1):
            status_class = {
                ExecutionStatus.PASSED: "success",
                ExecutionStatus.FAILED: "danger",
                ExecutionStatus.ERROR: "warning",
                ExecutionStatus.SKIPPED: "secondary",
            }.get(result.status, "secondary")
            
            status_text = {
                ExecutionStatus.PASSED: "✅ 通过",
                ExecutionStatus.FAILED: "❌ 失败",
                ExecutionStatus.ERROR: "⚠️ 错误",
                ExecutionStatus.SKIPPED: "⏭️ 跳过",
            }.get(result.status, "未知")
            
            duration_str = f"{result.duration:.2f}秒" if result.duration else "N/A"
            
            # 详细报告链接（使用 TestResult 中存储的 JSON 路径）
            detail_link = f"../{result.json_report_path}" if result.json_report_path else "#"
            
            error_html = f"""
            <div class="alert alert-danger mt-2">
                <strong>错误信息：</strong>{result.error_message}
            </div>
            """ if result.error_message else ""
            
            test_cases_html += f"""
            <tr>
                <td>{i}</td>
                <td>{result.test_case_name}</td>
                <td><span class="badge bg-{status_class}">{status_text}</span></td>
                <td>{duration_str}</td>
                <td>{len(result.steps) if result.steps else 0}</td>
                <td>
                    <button class="btn btn-sm btn-primary view-detail" data-json-url="{detail_link}" data-case-name="{result.test_case_name}">
                        查看详情
                    </button>
                </td>
            </tr>
            {f'<tr><td colspan="6">{error_html}</td></tr>' if error_html else ''}
            """
        
        html = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>测试聚合报告 - {system_name}</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <style>
        body {{
            padding: 20px;
            background-color: #f5f5f5;
        }}
        .report-header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 30px;
        }}
        .stat-card {{
            background: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            margin-bottom: 20px;
        }}
        .stat-value {{
            font-size: 2.5em;
            font-weight: bold;
        }}
        .stat-label {{
            color: #666;
            font-size: 0.9em;
        }}
    </style>
</head>
<body>
    <div class="container-fluid">
        <div class="report-header">
            <h1>📊 测试聚合报告</h1>
            <p class="mb-0">系统：{system_name} | 执行批次：{execution_id}</p>
            <p class="mb-0">执行时间：{datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
        </div>
        
        <div class="row">
            <div class="col-md-2">
                <div class="stat-card text-center">
                    <div class="stat-value text-primary">{total}</div>
                    <div class="stat-label">总用例数</div>
                </div>
            </div>
            <div class="col-md-2">
                <div class="stat-card text-center">
                    <div class="stat-value text-success">{passed}</div>
                    <div class="stat-label">通过</div>
                </div>
            </div>
            <div class="col-md-2">
                <div class="stat-card text-center">
                    <div class="stat-value text-danger">{failed}</div>
                    <div class="stat-label">失败</div>
                </div>
            </div>
            <div class="col-md-2">
                <div class="stat-card text-center">
                    <div class="stat-value text-warning">{error}</div>
                    <div class="stat-label">错误</div>
                </div>
            </div>
            <div class="col-md-2">
                <div class="stat-card text-center">
                    <div class="stat-value text-secondary">{skipped}</div>
                    <div class="stat-label">跳过</div>
                </div>
            </div>
            <div class="col-md-2">
                <div class="stat-card text-center">
                    <div class="stat-value {'text-success' if success_rate >= 80 else 'text-danger'}">{success_rate:.1f}%</div>
                    <div class="stat-label">成功率</div>
                </div>
            </div>
        </div>
        
        <div class="card">
            <div class="card-header">
                <h3>用例执行列表</h3>
            </div>
            <div class="card-body">
                <table class="table table-striped table-hover">
                    <thead>
                        <tr>
                            <th>#</th>
                            <th>用例名称</th>
                            <th>状态</th>
                            <th>耗时</th>
                            <th>步骤数</th>
                            <th>操作</th>
                        </tr>
                    </thead>
                    <tbody>
                        {test_cases_html}
                    </tbody>
                </table>
            </div>
        </div>
        
        <div class="mt-3 text-center text-muted">
            <p>总耗时: {total_duration:.2f}秒 | 报告生成时间: {datetime.now().strftime("%Y-%m-%d %H:%M:%S")}</p>
        </div>
    </div>
    
    <!-- 用例详情模态框 -->
    <div class="modal fade" id="caseDetailModal" tabindex="-1" aria-hidden="true">
        <div class="modal-dialog modal-xl modal-dialog-scrollable">
            <div class="modal-content">
                <div class="modal-header">
                    <h5 class="modal-title" id="caseDetailModalLabel">用例详情</h5>
                    <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button>
                </div>
                <div class="modal-body">
                    <div id="caseDetailContent">
                        <div class="text-center py-5">
                            <div class="spinner-border text-primary" role="status">
                                <span class="visually-hidden">加载中...</span>
                            </div>
                            <p class="mt-3">加载用例数据中...</p>
                        </div>
                    </div>
                </div>
                <div class="modal-footer">
                    <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">关闭</button>
                </div>
            </div>
        </div>
    </div>
    
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
    <script>
        // 查看用例详情
        document.querySelectorAll('.view-detail').forEach(button => {{
            button.addEventListener('click', async function() {{
                const jsonUrl = this.getAttribute('data-json-url');
                const caseName = this.getAttribute('data-case-name');
                
                // 更新模态框标题
                document.getElementById('caseDetailModalLabel').textContent = `用例详情 - ${{caseName}}`;
                
                // 显示模态框
                const modal = new bootstrap.Modal(document.getElementById('caseDetailModal'));
                modal.show();
                
                // 重置内容区域
                const contentDiv = document.getElementById('caseDetailContent');
                contentDiv.innerHTML = `
                    <div class="text-center py-5">
                        <div class="spinner-border text-primary" role="status">
                            <span class="visually-hidden">加载中...</span>
                        </div>
                        <p class="mt-3">加载用例数据中...</p>
                    </div>
                `;
                
                try {{
                    // 加载 JSON 数据
                    const response = await fetch(jsonUrl);
                    if (!response.ok) throw new Error('加载失败');
                    const data = await response.json();
                    
                    // 渲染用例详情
                    contentDiv.innerHTML = renderCaseDetail(data);
                }} catch (error) {{
                    contentDiv.innerHTML = `
                        <div class="alert alert-danger">
                            <h5>加载失败</h5>
                            <p>${{error.message}}</p>
                            <p>JSON 文件路径: ${{jsonUrl}}</p>
                        </div>
                    `;
                }}
            }});
        }});
        
        function renderCaseDetail(data) {{
            let html = '<div class="case-detail">';
            
            // 基本信息
            html += `
                <div class="card mb-3">
                    <div class="card-header bg-primary text-white"><h5 class="mb-0">📋 基本信息</h5></div>
                    <div class="card-body">
                        <table class="table table-bordered">
                            <tr><th width="20%">用例名称</th><td>${{data.test_case_name}}</td></tr>
                            <tr><th>执行状态</th><td><span class="badge bg-${{data.status === 'passed' ? 'success' : data.status === 'failed' ? 'danger' : 'warning'}}">${{data.status}}</span></td></tr>
                            <tr><th>执行耗时</th><td>${{data.duration ? data.duration.toFixed(2) + '秒' : 'N/A'}}</td></tr>
                            <tr><th>开始时间</th><td>${{data.start_time || 'N/A'}}</td></tr>
                            <tr><th>结束时间</th><td>${{data.end_time || 'N/A'}}</td></tr>
                            ${{data.error_message ? `<tr><th>错误信息</th><td class="text-danger">${{data.error_message}}</td></tr>` : ''}}
                        </table>
                    </div>
                </div>
            `;
            
            // 执行步骤
            if (data.steps && data.steps.length > 0) {{
                html += `
                    <div class="card mb-3">
                        <div class="card-header bg-info text-white"><h5 class="mb-0">🔄 执行步骤</h5></div>
                        <div class="card-body">
                            <div class="table-responsive">
                                <table class="table table-sm table-hover">
                                    <thead>
                                        <tr>
                                            <th width="5%">#</th>
                                            <th width="15%">操作</th>
                                            <th width="25%">元素</th>
                                            <th width="20%">值/参数</th>
                                            <th width="15%">状态</th>
                                            <th width="10%">耗时</th>
                                            <th width="10%">截图</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                `;
                
                data.steps.forEach((step, index) => {{
                    const statusClass = step.status === 'passed' ? 'success' : step.status === 'failed' ? 'danger' : 'secondary';
                    html += `
                        <tr>
                            <td>${{index + 1}}</td>
                            <td><code>${{step.action || 'N/A'}}</code></td>
                            <td>${{step.element_name || step.element_description || 'N/A'}}</td>
                            <td><small>${{step.value || step.url || step.query || 'N/A'}}</small></td>
                            <td><span class="badge bg-${{statusClass}}">${{step.status}}</span></td>
                            <td>${{step.duration ? step.duration.toFixed(2) + 's' : 'N/A'}}</td>
                            <td>${{step.screenshot_path ? '<a href="../' + step.screenshot_path + '" target="_blank">查看</a>' : '-'}}</td>
                        </tr>
                        ${{step.error_message ? `<tr><td colspan="7" class="bg-light"><small class="text-danger">错误: ${{step.error_message}}</small></td></tr>` : ''}}
                    `;
                }});
                
                html += `
                                    </tbody>
                                </table>
                            </div>
                        </div>
                    </div>
                `;
            }}
            
            // 用例转换信息（折叠面板）
            if (data.case_conversion) {{
                html += `
                    <div class="card mb-3">
                        <div class="card-header bg-secondary text-white"><h5 class="mb-0">🔀 用例转换过程</h5></div>
                        <div class="card-body">
                            <div class="accordion" id="caseConversionAccordion">
                `;
                
                if (data.case_conversion.natural_language) {{
                    html += `
                        <div class="accordion-item">
                            <h2 class="accordion-header">
                                <button class="accordion-button collapsed" type="button" data-bs-toggle="collapse" data-bs-target="#naturalLanguage">
                                    自然语言用例
                                </button>
                            </h2>
                            <div id="naturalLanguage" class="accordion-collapse collapse" data-bs-parent="#caseConversionAccordion">
                                <div class="accordion-body">
                                    <pre class="bg-light p-3"><code>${{JSON.stringify(data.case_conversion.natural_language, null, 2)}}</code></pre>
                                </div>
                            </div>
                        </div>
                    `;
                }}
                
                if (data.case_conversion.structured) {{
                    html += `
                        <div class="accordion-item">
                            <h2 class="accordion-header">
                                <button class="accordion-button collapsed" type="button" data-bs-toggle="collapse" data-bs-target="#structured">
                                    结构化用例
                                </button>
                            </h2>
                            <div id="structured" class="accordion-collapse collapse" data-bs-parent="#caseConversionAccordion">
                                <div class="accordion-body">
                                    <pre class="bg-light p-3"><code>${{JSON.stringify(data.case_conversion.structured, null, 2)}}</code></pre>
                                </div>
                            </div>
                        </div>
                    `;
                }}
                
                if (data.case_conversion.precise) {{
                    html += `
                        <div class="accordion-item">
                            <h2 class="accordion-header">
                                <button class="accordion-button collapsed" type="button" data-bs-toggle="collapse" data-bs-target="#precise">
                                    精准用例
                                </button>
                            </h2>
                            <div id="precise" class="accordion-collapse collapse" data-bs-parent="#caseConversionAccordion">
                                <div class="accordion-body">
                                    <pre class="bg-light p-3"><code>${{JSON.stringify(data.case_conversion.precise, null, 2)}}</code></pre>
                                </div>
                            </div>
                        </div>
                    `;
                }}
                
                html += `
                            </div>
                        </div>
                    </div>
                `;
            }}
            
            // Trace 分析（如果有）
            if (data.trace_analysis) {{
                html += `
                    <div class="card mb-3">
                        <div class="card-header bg-warning text-dark"><h5 class="mb-0">🔍 Trace 分析</h5></div>
                        <div class="card-body">
                            <p><strong>总结:</strong> ${{data.trace_analysis.overall_summary}}</p>
                            ${{data.trace_analysis.console_analysis ? `
                                <h6>Console 消息:</h6>
                                <p>错误: ${{data.trace_analysis.console_analysis.error_count}}, 警告: ${{data.trace_analysis.console_analysis.warning_count}}</p>
                            ` : ''}}
                            ${{data.trace_analysis.network_analysis ? `
                                <h6>网络请求:</h6>
                                <p>失败请求: ${{data.trace_analysis.network_analysis.failed_requests.length}}</p>
                            ` : ''}}
                        </div>
                    </div>
                `;
            }}
            
            html += '</div>';
            return html;
        }}
    </script>
</body>
</html>
"""
        return html

