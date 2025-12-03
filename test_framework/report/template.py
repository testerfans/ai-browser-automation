"""
HTML 报告模板
"""

def get_report_html_template() -> str:
    """获取报告HTML模板"""
    return """<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>测试聚合报告 - {system_name}</title>
    <link href="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/css/bootstrap.min.css" rel="stylesheet">
    <link href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.0.0/css/all.min.css" rel="stylesheet">
    <style>
{custom_css}
    </style>
</head>
<body>
    <div class="container-fluid">
        <div class="report-header">
            <h1><i class="fas fa-chart-bar"></i> 测试聚合报告</h1>
            <p class="mb-0">系统：{system_name} | 执行批次：{execution_id}</p>
            <p class="mb-0">执行时间：{execution_time}</p>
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
                    <div class="stat-value {success_rate_class}">{success_rate:.1f}%</div>
                    <div class="stat-label">成功率</div>
                </div>
            </div>
        </div>
        
        <div class="card">
            <div class="card-header">
                <h3><i class="fas fa-list"></i> 用例执行列表</h3>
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
                    <tbody id="test-cases-tbody">
{test_cases_html}
                    </tbody>
                </table>
            </div>
        </div>
        
        <div class="mt-3 text-center text-muted">
            <p>总耗时: {total_duration:.2f}秒 | 报告生成时间: {generation_time}</p>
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
                    <div id="caseDetailContent"></div>
                </div>
                <div class="modal-footer">
                    <button type="button" class="btn btn-secondary" data-bs-dismiss="modal">关闭</button>
                </div>
            </div>
        </div>
    </div>
    
    <!-- 图片查看模态框 -->
    <div class="modal fade" id="imageModal" tabindex="-1" aria-hidden="true">
        <div class="modal-dialog modal-xl modal-dialog-centered">
            <div class="modal-content">
                <div class="modal-header">
                    <h5 class="modal-title">截图查看</h5>
                    <button type="button" class="btn-close" data-bs-dismiss="modal" aria-label="Close"></button>
                </div>
                <div class="modal-body text-center">
                    <img id="modalImage" src="" class="img-fluid" alt="截图">
                </div>
            </div>
        </div>
    </div>
    
    <script src="https://cdn.jsdelivr.net/npm/bootstrap@5.1.3/dist/js/bootstrap.bundle.min.js"></script>
    <script>
        // 内联所有用例数据
        const casesData = {cases_data_json};
        
{custom_js}
    </script>
</body>
</html>
"""


def get_custom_css() -> str:
    """获取自定义CSS"""
    return """        body {
            padding: 20px;
            background-color: #f5f5f5;
        }
        .report-header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 30px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }
        .report-header i {
            margin-right: 10px;
        }
        .stat-card {
            background: white;
            padding: 20px;
            border-radius: 8px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            margin-bottom: 20px;
            transition: transform 0.2s;
        }
        .stat-card:hover {
            transform: translateY(-5px);
            box-shadow: 0 4px 8px rgba(0,0,0,0.15);
        }
        .stat-value {
            font-size: 2.5em;
            font-weight: bold;
        }
        .stat-label {
            color: #666;
            font-size: 0.9em;
        }
        .card {
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            border: none;
        }
        .card-header {
            background: white;
            border-bottom: 2px solid #f0f0f0;
        }
        .card-header i {
            margin-right: 10px;
        }
        .screenshot-thumbnail {
            width: 100px;
            height: 60px;
            object-fit: cover;
            cursor: pointer;
            border-radius: 4px;
            margin: 2px;
            transition: transform 0.2s;
        }
        .screenshot-thumbnail:hover {
            transform: scale(1.1);
            box-shadow: 0 2px 8px rgba(0,0,0,0.3);
        }
        .trace-link {
            color: #ff9800;
            text-decoration: none;
        }
        .trace-link:hover {
            color: #f57c00;
            text-decoration: underline;
        }
        #modalImage {
            max-width: 100%;
            max-height: 80vh;
        }
        .steps-gallery {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            margin-top: 10px;
        }"""


def get_custom_js() -> str:
    """获取自定义JavaScript"""
    return """        // 查看用例详情
        document.querySelectorAll('.view-detail').forEach(button => {
            button.addEventListener('click', function() {
                const caseIndex = parseInt(this.getAttribute('data-case-index'));
                const caseData = casesData[caseIndex];
                
                if (!caseData) {
                    alert('用例数据不存在');
                    return;
                }
                
                // 更新模态框标题
                document.getElementById('caseDetailModalLabel').textContent = `用例详情 - ${caseData.test_case_name}`;
                
                // 渲染详情内容
                document.getElementById('caseDetailContent').innerHTML = renderCaseDetail(caseData);
                
                // 显示模态框
                const modal = new bootstrap.Modal(document.getElementById('caseDetailModal'));
                modal.show();
            });
        });
        
        // 查看图片
        function viewImage(imagePath) {
            document.getElementById('modalImage').src = imagePath;
            const modal = new bootstrap.Modal(document.getElementById('imageModal'));
            modal.show();
        }
        
        // 渲染用例详情
        function renderCaseDetail(data) {
            let html = '<div class="case-detail">';
            
            // 基本信息
            html += `
                <div class="card mb-3">
                    <div class="card-header bg-primary text-white">
                        <h5 class="mb-0"><i class="fas fa-info-circle"></i> 基本信息</h5>
                    </div>
                    <div class="card-body">
                        <table class="table table-bordered">
                            <tr><th width="20%">用例名称</th><td>${data.test_case_name}</td></tr>
                            <tr><th>执行状态</th><td><span class="badge bg-${data.status === 'passed' ? 'success' : data.status === 'failed' ? 'danger' : 'warning'}">${data.status}</span></td></tr>
                            <tr><th>执行耗时</th><td>${data.duration ? data.duration.toFixed(2) + '秒' : 'N/A'}</td></tr>
                            <tr><th>开始时间</th><td>${data.start_time || 'N/A'}</td></tr>
                            <tr><th>结束时间</th><td>${data.end_time || 'N/A'}</td></tr>
                            ${data.error_message ? `<tr><th>错误信息</th><td class="text-danger">${escapeHtml(data.error_message)}</td></tr>` : ''}
                        </table>
                    </div>
                </div>
            `;
            
            // 执行步骤
            if (data.steps && data.steps.length > 0) {
                html += `
                    <div class="card mb-3">
                        <div class="card-header bg-info text-white">
                            <h5 class="mb-0"><i class="fas fa-tasks"></i> 执行步骤</h5>
                        </div>
                        <div class="card-body">
                            <div class="table-responsive">
                                <table class="table table-sm table-hover">
                                    <thead>
                                        <tr>
                                            <th width="5%">#</th>
                                            <th width="15%">操作</th>
                                            <th width="25%">元素</th>
                                            <th width="20%">值/参数</th>
                                            <th width="10%">状态</th>
                                            <th width="10%">耗时</th>
                                            <th width="15%">截图</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                `;
                
                data.steps.forEach((step, index) => {
                    const statusClass = step.status === 'passed' ? 'success' : step.status === 'failed' ? 'danger' : 'secondary';
                    html += `
                        <tr>
                            <td>${index + 1}</td>
                            <td><code>${step.action || 'N/A'}</code></td>
                            <td>${escapeHtml(step.element_name || step.element_description || 'N/A')}</td>
                            <td><small>${escapeHtml(step.value || step.url || step.query || 'N/A')}</small></td>
                            <td><span class="badge bg-${statusClass}">${step.status}</span></td>
                            <td>${step.duration ? step.duration.toFixed(2) + 's' : 'N/A'}</td>
                            <td>${step.screenshot_path ? `<img src="${step.screenshot_path}" class="screenshot-thumbnail" onclick="viewImage('${step.screenshot_path}')" alt="截图${index + 1}">` : '-'}</td>
                        </tr>
                        ${step.error_message ? `<tr><td colspan="7" class="bg-light"><small class="text-danger"><i class="fas fa-exclamation-triangle"></i> ${escapeHtml(step.error_message)}</small></td></tr>` : ''}
                    `;
                });
                
                html += `
                                    </tbody>
                                </table>
                            </div>
                        </div>
                    </div>
                `;
                
                // 截图画廊
                const screenshots = data.screenshots || [];
                if (screenshots.length > 0) {
                    html += `
                        <div class="card mb-3">
                            <div class="card-header bg-secondary text-white">
                                <h5 class="mb-0"><i class="fas fa-images"></i> 截图画廊 (${screenshots.length}张)</h5>
                            </div>
                            <div class="card-body">
                                <div class="steps-gallery">
                    `;
                    screenshots.forEach((screenshot, index) => {
                        html += `<img src="${screenshot}" class="screenshot-thumbnail" onclick="viewImage('${screenshot}')" alt="截图${index + 1}">`;
                    });
                    html += `
                                </div>
                            </div>
                        </div>
                    `;
                }
            }
            
            // Trace 分析
            if (data.trace_analysis) {
                html += `
                    <div class="card mb-3">
                        <div class="card-header bg-warning text-dark">
                            <h5 class="mb-0"><i class="fas fa-bug"></i> Trace 分析</h5>
                        </div>
                        <div class="card-body">
                            <p><strong>总结:</strong> ${data.trace_analysis.overall_summary}</p>
                            ${data.trace_analysis.console_analysis ? `
                                <h6><i class="fas fa-terminal"></i> Console 消息:</h6>
                                <p>错误: <span class="badge bg-danger">${data.trace_analysis.console_analysis.error_count}</span>, 
                                   警告: <span class="badge bg-warning">${data.trace_analysis.console_analysis.warning_count}</span></p>
                            ` : ''}
                            ${data.trace_analysis.network_analysis ? `
                                <h6><i class="fas fa-network-wired"></i> 网络请求:</h6>
                                <p>失败请求: <span class="badge bg-danger">${data.trace_analysis.network_analysis.failed_requests ? data.trace_analysis.network_analysis.failed_requests.length : 0}</span></p>
                            ` : ''}
                            ${data.trace_analysis.trace_path ? `
                                <p><a href="${data.trace_analysis.trace_path}" class="btn btn-sm btn-warning trace-link" download>
                                    <i class="fas fa-download"></i> 下载 Trace 文件
                                </a></p>
                                <small class="text-muted">提示：可以使用 <code>playwright show-trace ${data.trace_analysis.trace_path}</code> 查看详细 trace</small>
                            ` : ''}
                        </div>
                    </div>
                `;
            }
            
            // 用例转换过程
            if (data.case_conversion) {
                html += `
                    <div class="card mb-3">
                        <div class="card-header bg-secondary text-white">
                            <h5 class="mb-0"><i class="fas fa-exchange-alt"></i> 用例转换过程</h5>
                        </div>
                        <div class="card-body">
                            <div class="accordion" id="caseConversionAccordion">
                `;
                
                if (data.case_conversion.natural_language) {
                    html += `
                        <div class="accordion-item">
                            <h2 class="accordion-header">
                                <button class="accordion-button collapsed" type="button" data-bs-toggle="collapse" data-bs-target="#naturalLanguage">
                                    自然语言用例
                                </button>
                            </h2>
                            <div id="naturalLanguage" class="accordion-collapse collapse" data-bs-parent="#caseConversionAccordion">
                                <div class="accordion-body">
                                    <pre class="bg-light p-3"><code>${JSON.stringify(data.case_conversion.natural_language, null, 2)}</code></pre>
                                </div>
                            </div>
                        </div>
                    `;
                }
                
                if (data.case_conversion.structured) {
                    html += `
                        <div class="accordion-item">
                            <h2 class="accordion-header">
                                <button class="accordion-button collapsed" type="button" data-bs-toggle="collapse" data-bs-target="#structured">
                                    结构化用例
                                </button>
                            </h2>
                            <div id="structured" class="accordion-collapse collapse" data-bs-parent="#caseConversionAccordion">
                                <div class="accordion-body">
                                    <pre class="bg-light p-3"><code>${JSON.stringify(data.case_conversion.structured, null, 2)}</code></pre>
                                </div>
                            </div>
                        </div>
                    `;
                }
                
                if (data.case_conversion.precise) {
                    html += `
                        <div class="accordion-item">
                            <h2 class="accordion-header">
                                <button class="accordion-button collapsed" type="button" data-bs-toggle="collapse" data-bs-target="#precise">
                                    精准用例
                                </button>
                            </h2>
                            <div id="precise" class="accordion-collapse collapse" data-bs-parent="#caseConversionAccordion">
                                <div class="accordion-body">
                                    <pre class="bg-light p-3"><code>${JSON.stringify(data.case_conversion.precise, null, 2)}</code></pre>
                                </div>
                            </div>
                        </div>
                    `;
                }
                
                html += `
                            </div>
                        </div>
                    </div>
                `;
            }
            
            html += '</div>';
            return html;
        }
        
        // HTML 转义
        function escapeHtml(text) {
            if (!text) return '';
            const div = document.createElement('div');
            div.textContent = text;
            return div.innerHTML;
        }"""

