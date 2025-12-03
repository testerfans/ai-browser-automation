"""
React组件识别规则

实现React框架的组件识别规则
"""

from test_framework.components.base import ComponentRule


def get_react_rules() -> list[ComponentRule]:
    """
    获取React组件识别规则
    
    Returns:
        React组件规则列表
    """
    rules = []
    
    # 支持的React UI库
    ui_libraries = [
        "antd",  # Ant Design
        "material-ui",  # Material UI
        "chakra-ui",  # Chakra UI
        "react-bootstrap",  # React Bootstrap
        "semantic-ui-react",  # Semantic UI React
    ]
    
    # 组件类型映射
    component_type_map = {
        "button": "按钮",
        "input": "输入框",
        "select": "下拉框",
        "checkbox": "复选框",
        "radio": "单选框",
        "textarea": "文本域",
        "date-picker": "日期选择器",
        "time-picker": "时间选择器",
        "form": "表单",
        "table": "表格",
        "modal": "模态框",
        "dropdown": "下拉菜单",
        "menu": "菜单",
        "tab": "标签页",
        "tree": "树组件",
        "card": "卡片",
        "avatar": "头像",
        "badge": "徽章",
        "alert": "警告提示",
        "message": "消息提示",
        "notification": "通知",
        "popconfirm": "确认弹窗",
        "tooltip": "提示框",
        "drawer": "抽屉",
        "steps": "步骤条",
        "pagination": "分页",
        "breadcrumb": "面包屑",
        "progress": "进度条",
        "skeleton": "骨架屏",
        "switch": "开关",
        "rate": "评分",
        "slider": "滑块",
        "upload": "上传",
        "collapse": "折叠面板",
        "timeline": "时间轴",
        "tag": "标签",
        "divider": "分割线",
        "space": "间距",
        "grid": "栅格",
        "row": "行",
        "col": "列",
    }
    
    # 生成组件规则
    for lib in ui_libraries:
        for component_key, component_type in component_type_map.items():
            # 构建选择器
            # 支持多种命名方式：
            # - Ant Design: class="ant-btn"
            # - Material UI: class="MuiButton-root"
            # - Chakra UI: data-testid="button"
            # - React Bootstrap: class="btn btn-primary"
            # - Semantic UI: class="ui button"
            
            selectors = []
            
            if lib == "antd":
                # Ant Design: class="ant-btn"
                selectors.append(f"[class*='ant-{component_key}']")
            elif lib == "material-ui":
                # Material UI: class="MuiButton-root"
                camel_case = component_key.replace("-", " ").title().replace(" ", "")
                selectors.append(f"[class*='Mui{component_key.title()}']")
            elif lib == "chakra-ui":
                # Chakra UI: data-testid="button"
                selectors.append(f"[data-testid='{component_key}']")
            elif lib == "react-bootstrap":
                # React Bootstrap: class="btn btn-primary"
                selectors.append(f"[class*='{component_key}']")
            elif lib == "semantic-ui-react":
                # Semantic UI: class="ui button"
                selectors.append(f"[class*='{component_key}']")
            
            # 添加通用选择器
            selectors.append(f"[data-testid*='{component_key}']")
            selectors.append(f"[id*='{component_key}']")
            
            # 创建规则
            rule = ComponentRule(
                name=f"{lib}_{component_key}",
                priority=10,
                matcher=lambda element, selectors=selectors: any(selector in element.get("className", "") for selector in selectors),
                extractor=lambda element, component_type=component_type: {
                    "component_type": component_type,
                    "confidence": 0.95,
                    "source": "react",
                    "framework": "react",
                    "ui_library": lib,
                },
                framework="react",
                metadata={
                    "ui_library": lib,
                    "component_key": component_key,
                    "selectors": selectors,
                }
            )
            
            rules.append(rule)
    
    return rules
