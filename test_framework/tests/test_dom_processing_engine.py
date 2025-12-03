"""
DOM处理引擎单元测试
测试DOM提取、元素匹配和三层漏斗策略
"""

import pytest
from test_framework.core.dom_processing_engine import DOMProcessingEngine, DOMStrategy
from test_framework.dom.models import DOMState, DOMNode, NodeType
from test_framework.components.base import CustomComponentLibrary


class TestDOMProcessingEngine:
    """DOM处理引擎测试类"""
    
    def test_engine_initialization(self):
        """测试DOM处理引擎初始化"""
        engine = DOMProcessingEngine()
        assert engine is not None
        assert engine.component_library is not None
        
    def test_dom_strategy_enum(self):
        """测试DOM策略枚举值"""
        assert DOMStrategy.INTERACTIVE.value == "interactive"
        assert DOMStrategy.ALL_VISIBLE.value == "all_visible"
        assert DOMStrategy.TEXT_ONLY.value == "text_only"
        assert DOMStrategy.COMPRESSED.value == "compressed"
    
    def test_build_dom_state(self):
        """测试构建DOM状态"""
        engine = DOMProcessingEngine()
        
        # 创建测试元素数据
        test_elements = [
            {
                'tagName': 'button',
                'className': ['ant-btn', 'ant-btn-primary'],
                'type': '按钮',
                'text': '登录',
                'textContent': '登录',
                'placeholder': '',
                'label': '',
                'value': '',
                'attributes': {
                    'id': 'login-button',
                    'class': 'ant-btn ant-btn-primary',
                    'data-test-id': 'test-1-button'
                },
                'state': {
                    'isVisible': True,
                    'isClickable': True,
                    'isEditable': False
                },
                'options': [],
                'context': {
                    'parentId': None,
                    'backendNodeId': 1
                },
                'xpath': '',
                'confidence': 0.95,
                'source': 'generic',
                'meta': {
                    'index': 0
                }
            },
            {
                'tagName': 'input',
                'className': ['ant-input'],
                'type': '输入框',
                'text': '用户名',
                'textContent': '',
                'placeholder': '请输入用户名',
                'label': '用户名',
                'value': '',
                'attributes': {
                    'id': 'username-input',
                    'class': 'ant-input',
                    'data-test-id': 'test-2-input'
                },
                'state': {
                    'isVisible': True,
                    'isClickable': False,
                    'isEditable': True
                },
                'options': [],
                'context': {
                    'parentId': None,
                    'backendNodeId': 2
                },
                'xpath': '',
                'confidence': 0.9,
                'source': 'generic',
                'meta': {
                    'index': 1
                }
            }
        ]
        
        # 构建DOM状态
        dom_state = engine._build_dom_state(test_elements)
        
        # 验证DOM状态
        assert dom_state is not None
        assert isinstance(dom_state, DOMState)
        assert len(dom_state.selector_map) == 2
        
        # 验证DOM节点
        for node_id, node in dom_state.selector_map.items():
            assert isinstance(node, DOMNode)
            assert node.node_type == NodeType.ELEMENT_NODE
            assert node.metadata is not None
        
        print(f"✅ 成功构建DOM状态，包含 {len(dom_state.selector_map)} 个节点")
    
    def test_match_by_data_test_id(self):
        """测试通过data-test-id匹配元素"""
        engine = DOMProcessingEngine()
        
        # 创建测试DOM状态
        test_node = DOMNode(
            node_id=1,
            backend_node_id=1,
            node_type=NodeType.ELEMENT_NODE,
            node_name='button',
            metadata={
                'attributes': {
                    'data-test-id': 'login-button'
                },
                'state': {
                    'isVisible': True
                }
            }
        )
        
        dom_state = DOMState(
            selector_map={1: test_node}
        )
        
        # 测试匹配
        matched_node = engine._match_by_data_test_id(dom_state, 'login-button')
        assert matched_node is not None
        assert matched_node == test_node
        
        # 测试不匹配的情况
        unmatched_node = engine._match_by_data_test_id(dom_state, 'non-existent')
        assert unmatched_node is None
    
    def test_match_by_text_exact(self):
        """测试通过文本精确匹配元素"""
        engine = DOMProcessingEngine()
        
        # 创建测试DOM状态
        test_node = DOMNode(
            node_id=1,
            backend_node_id=1,
            node_type=NodeType.ELEMENT_NODE,
            node_name='button',
            metadata={
                'textContent': '登录按钮',
                'state': {
                    'isVisible': True
                }
            }
        )
        
        dom_state = DOMState(
            selector_map={1: test_node}
        )
        
        # 测试精确匹配
        matched_node = engine._match_by_text(dom_state, '登录按钮', exact=True)
        assert matched_node is not None
        assert matched_node == test_node
        
        # 测试不匹配的情况
        unmatched_node = engine._match_by_text(dom_state, '登录', exact=True)
        assert unmatched_node is None
    
    def test_match_by_text_fuzzy(self):
        """测试通过文本模糊匹配元素"""
        engine = DOMProcessingEngine()
        
        # 创建测试DOM状态
        test_node = DOMNode(
            node_id=1,
            backend_node_id=1,
            node_type=NodeType.ELEMENT_NODE,
            node_name='button',
            metadata={
                'textContent': '登录按钮',
                'state': {
                    'isVisible': True
                }
            }
        )
        
        dom_state = DOMState(
            selector_map={1: test_node}
        )
        
        # 测试模糊匹配
        matched_node = engine._match_by_text(dom_state, '登录', exact=False)
        assert matched_node is not None
        assert matched_node == test_node
    
    def test_match_by_context(self):
        """测试通过上下文匹配元素"""
        engine = DOMProcessingEngine()
        
        # 创建测试DOM状态
        button_node = DOMNode(
            node_id=1,
            backend_node_id=1,
            node_type=NodeType.ELEMENT_NODE,
            node_name='button',
            metadata={
                'type': '按钮',
                'textContent': '登录',
                'state': {
                    'isVisible': True,
                    'isClickable': True,
                    'isEditable': False
                }
            }
        )
        
        input_node = DOMNode(
            node_id=2,
            backend_node_id=2,
            node_type=NodeType.ELEMENT_NODE,
            node_name='input',
            metadata={
                'type': '输入框',
                'textContent': '',
                'placeholder': '请输入用户名',
                'state': {
                    'isVisible': True,
                    'isClickable': False,
                    'isEditable': True
                }
            }
        )
        
        dom_state = DOMState(
            selector_map={1: button_node, 2: input_node}
        )
        
        # 测试点击操作匹配按钮
        matched_button = engine._match_by_context(dom_state, '登录', 'click')
        assert matched_button is not None
        assert matched_button == button_node
        
        # 测试输入操作匹配输入框
        matched_input = engine._match_by_context(dom_state, '用户名', 'input')
        assert matched_input is not None
        assert matched_input == input_node
    
    def test_match_element(self):
        """测试综合元素匹配"""
        engine = DOMProcessingEngine()
        
        # 创建测试DOM状态
        button_node = DOMNode(
            node_id=1,
            backend_node_id=1,
            node_type=NodeType.ELEMENT_NODE,
            node_name='button',
            metadata={
                'type': '按钮',
                'textContent': '登录',
                'attributes': {
                    'data-test-id': 'login-button'
                },
                'state': {
                    'isVisible': True,
                    'isClickable': True
                }
            }
        )
        
        dom_state = DOMState(
            selector_map={1: button_node}
        )
        
        # 测试通过文本匹配
        matched_by_text = engine.match_element(dom_state, '登录', 'click')
        assert matched_by_text is not None
        assert matched_by_text == button_node
        
        # 测试通过data-test-id匹配
        matched_by_test_id = engine.match_element(dom_state, 'login-button', 'click')
        assert matched_by_test_id is not None
        assert matched_by_test_id == button_node
    
    def test_calculate_text_similarity(self):
        """测试文本相似度计算"""
        engine = DOMProcessingEngine()
        
        # 测试完全匹配
        similarity1 = engine._calculate_text_similarity('登录按钮', '登录按钮')
        assert similarity1 == 1.0
        
        # 测试部分匹配
        similarity2 = engine._calculate_text_similarity('登录', '登录按钮')
        assert 0.5 < similarity2 < 1.0
        
        # 测试不匹配
        similarity3 = engine._calculate_text_similarity('登录', '注册')
        assert similarity3 < 0.5
        
        # 测试空字符串
        similarity4 = engine._calculate_text_similarity('', '登录按钮')
        assert similarity4 == 0.0
        
        similarity5 = engine._calculate_text_similarity('登录按钮', '')
        assert similarity5 == 0.0
    
    def test_element_type_mapping(self):
        """测试元素类型映射"""
        engine = DOMProcessingEngine()
        
        # 创建测试DOM状态
        button_node = DOMNode(
            node_id=1,
            backend_node_id=1,
            node_type=NodeType.ELEMENT_NODE,
            node_name='button',
            metadata={
                'type': '按钮',
                'textContent': '登录',
                'state': {
                    'isVisible': True
                }
            }
        )
        
        input_node = DOMNode(
            node_id=2,
            backend_node_id=2,
            node_type=NodeType.ELEMENT_NODE,
            node_name='input',
            metadata={
                'type': '输入框',
                'textContent': '',
                'placeholder': '请输入用户名',
                'state': {
                    'isVisible': True
                }
            }
        )
        
        select_node = DOMNode(
            node_id=3,
            backend_node_id=3,
            node_type=NodeType.ELEMENT_NODE,
            node_name='select',
            metadata={
                'type': '下拉框',
                'textContent': '',
                'state': {
                    'isVisible': True
                }
            }
        )
        
        dom_state = DOMState(
            selector_map={1: button_node, 2: input_node, 3: select_node}
        )
        
        # 测试不同操作类型的元素匹配
        click_match = engine.match_element(dom_state, '登录', 'click')
        assert click_match is not None
        assert click_match == button_node
        
        input_match = engine.match_element(dom_state, '用户名', 'input')
        assert input_match is not None
        assert input_match == input_node
        
        select_match = engine.match_element(dom_state, '下拉框', 'select')
        assert select_match is not None
        assert select_match == select_node
    
    def test_dom_state_attributes(self):
        """测试DOM状态属性访问"""
        # 创建测试DOM节点
        test_node = DOMNode(
            node_id=1,
            backend_node_id=1,
            node_type=NodeType.ELEMENT_NODE,
            node_name='button',
            metadata={
                'type': '按钮',
                'label': '登录按钮',
                'placeholder': '',
                'options': [],
                'state': {
                    'isVisible': True
                }
            }
        )
        
        dom_state = DOMState(
            selector_map={1: test_node}
        )
        
        # 测试DOM节点属性访问
        assert test_node.type == '按钮'
        assert test_node.label == '登录按钮'
        assert test_node.placeholder == ''
        assert test_node.options == []
        assert test_node.state['isVisible'] is True
        assert test_node.tag_name == 'button'
        assert test_node.parent is None
        assert test_node.children == []
    
    def test_component_library_integration(self):
        """测试组件库集成"""
        # 创建自定义组件库
        component_library = CustomComponentLibrary()
        
        # 初始化DOM处理引擎，使用自定义组件库
        engine = DOMProcessingEngine(component_library=component_library)
        
        # 验证组件库集成
        assert engine.component_library == component_library
        
        # 测试获取组件规则
        js_rules = component_library.get_rules_for_js()
        assert isinstance(js_rules, list)
        
        print(f"✅ 组件库集成测试通过，包含 {len(js_rules)} 条规则")
