"""
Trace 分析器
分析 Playwright trace 中的 console 和网络错误
"""

import logging
from typing import Dict, List, Any, Optional
from pathlib import Path

logger = logging.getLogger(__name__)


class TraceAnalyzer:
    """Trace 分析器"""
    
    def __init__(self):
        """初始化分析器"""
        pass
    
    def analyze_console_messages(self, console_messages: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        分析 console 消息
        
        Args:
            console_messages: console 消息列表
            
        Returns:
            分析结果字典
        """
        if not console_messages:
            return {
                'total_count': 0,
                'error_count': 0,
                'warning_count': 0,
                'errors': [],
                'warnings': [],
                'summary': '无 console 错误或警告'
            }
        
        errors = []
        warnings = []
        
        for msg in console_messages:
            msg_type = msg.get('type', '')
            text = msg.get('text', '')
            location = msg.get('location', {})
            
            entry = {
                'text': text,
                'location': location
            }
            
            if msg_type == 'error':
                errors.append(entry)
            elif msg_type == 'warning':
                warnings.append(entry)
        
        total_count = len(console_messages)
        error_count = len(errors)
        warning_count = len(warnings)
        
        # 生成摘要
        summary_parts = []
        if error_count > 0:
            summary_parts.append(f"{error_count} 个错误")
        if warning_count > 0:
            summary_parts.append(f"{warning_count} 个警告")
        
        summary = "发现 " + "、".join(summary_parts) if summary_parts else "无显著问题"
        
        return {
            'total_count': total_count,
            'error_count': error_count,
            'warning_count': warning_count,
            'errors': errors,
            'warnings': warnings,
            'summary': summary
        }
    
    def analyze_network_errors(self, network_errors: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        分析网络错误
        
        Args:
            network_errors: 网络错误列表
            
        Returns:
            分析结果字典
        """
        if not network_errors:
            return {
                'total_count': 0,
                'failed_requests': [],
                'error_types': {},
                'summary': '无网络请求失败'
            }
        
        failed_requests = []
        error_types: Dict[str, int] = {}
        
        for error in network_errors:
            url = error.get('url', '')
            method = error.get('method', 'GET')
            error_msg = error.get('error', 'Unknown error')
            
            # 统计错误类型
            error_key = str(error_msg)
            error_types[error_key] = error_types.get(error_key, 0) + 1
            
            failed_requests.append({
                'url': url,
                'method': method,
                'error': error_msg
            })
        
        total_count = len(network_errors)
        
        # 生成摘要
        summary = f"发现 {total_count} 个网络请求失败"
        if error_types:
            most_common_error = max(error_types, key=error_types.get)  # type: ignore
            summary += f"，主要错误: {most_common_error}"
        
        return {
            'total_count': total_count,
            'failed_requests': failed_requests,
            'error_types': error_types,
            'summary': summary
        }
    
    def analyze_trace(
        self,
        console_messages: List[Dict[str, Any]],
        network_errors: List[Dict[str, Any]],
        trace_path: Optional[Path] = None
    ) -> Dict[str, Any]:
        """
        综合分析 trace
        
        Args:
            console_messages: console 消息列表
            network_errors: 网络错误列表
            trace_path: trace 文件路径
            
        Returns:
            完整分析结果
        """
        console_analysis = self.analyze_console_messages(console_messages)
        network_analysis = self.analyze_network_errors(network_errors)
        
        # 判断是否有严重问题
        has_critical_issues = (
            console_analysis['error_count'] > 0 or
            network_analysis['total_count'] > 0
        )
        
        # 生成总体摘要
        if not has_critical_issues:
            overall_summary = "✅ 未发现显著问题"
        else:
            issues = []
            if console_analysis['error_count'] > 0:
                issues.append(f"{console_analysis['error_count']} 个 console 错误")
            if network_analysis['total_count'] > 0:
                issues.append(f"{network_analysis['total_count']} 个网络错误")
            overall_summary = "⚠️ " + "、".join(issues)
        
        return {
            'trace_path': str(trace_path) if trace_path else None,
            'console_analysis': console_analysis,
            'network_analysis': network_analysis,
            'has_critical_issues': has_critical_issues,
            'overall_summary': overall_summary
        }
    
    def generate_trace_report_html(self, trace_analysis: Dict[str, Any]) -> str:
        """
        生成 trace 分析的 HTML 报告片段
        
        Args:
            trace_analysis: trace 分析结果
            
        Returns:
            HTML 字符串
        """
        console_analysis = trace_analysis.get('console_analysis', {})
        network_analysis = trace_analysis.get('network_analysis', {})
        trace_path = trace_analysis.get('trace_path')
        
        html = []
        html.append('<div class="trace-analysis">')
        html.append(f'<h3>Trace 分析</h3>')
        html.append(f'<p><strong>总体摘要:</strong> {trace_analysis.get("overall_summary", "N/A")}</p>')
        
        if trace_path:
            html.append(f'<p><strong>Trace 文件:</strong> <code>{trace_path}</code></p>')
        
        # Console 分析
        html.append('<h4>Console 消息</h4>')
        html.append(f'<p>{console_analysis.get("summary", "N/A")}</p>')
        
        if console_analysis.get('error_count', 0) > 0:
            html.append('<details><summary>Console 错误详情</summary>')
            html.append('<ul>')
            for error in console_analysis.get('errors', []):
                html.append(f'<li><code>{error.get("text", "")}</code>')
                if error.get('location'):
                    html.append(f' <small>(位置: {error.get("location")})</small>')
                html.append('</li>')
            html.append('</ul>')
            html.append('</details>')
        
        if console_analysis.get('warning_count', 0) > 0:
            html.append('<details><summary>Console 警告详情</summary>')
            html.append('<ul>')
            for warning in console_analysis.get('warnings', []):
                html.append(f'<li><code>{warning.get("text", "")}</code>')
                if warning.get('location'):
                    html.append(f' <small>(位置: {warning.get("location")})</small>')
                html.append('</li>')
            html.append('</ul>')
            html.append('</details>')
        
        # 网络分析
        html.append('<h4>网络请求</h4>')
        html.append(f'<p>{network_analysis.get("summary", "N/A")}</p>')
        
        if network_analysis.get('total_count', 0) > 0:
            html.append('<details><summary>失败请求详情</summary>')
            html.append('<ul>')
            for req in network_analysis.get('failed_requests', []):
                html.append(f'<li><code>{req.get("method", "GET")} {req.get("url", "")}</code>')
                html.append(f'<br><small>错误: {req.get("error", "Unknown")}</small></li>')
            html.append('</ul>')
            html.append('</details>')
        
        html.append('</div>')
        
        return '\n'.join(html)

