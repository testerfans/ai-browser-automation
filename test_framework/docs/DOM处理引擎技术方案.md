# DOM处理引擎技术方案

**日期**: 2025-11-21  
**目标**: 设计通用的、基于浏览器原生API的DOM处理方案

---

## 一、问题分析

### 1.1 现有方案的问题

**现有 `buildDomTree.js` 的问题**：
- ❌ **框架特定**：大量硬编码的类名（`el-*`, `ant-*`），只支持 Element UI 和 Ant Design
- ❌ **维护成本高**：新增UI框架需要大量修改代码
- ❌ **通用性差**：无法适配其他框架（如 Material UI、Bootstrap、原生HTML等）

### 1.2 需求

1. **通用性**：支持所有Web框架和技术栈
2. **实时性**：DOM获取必须是实时的（每次操作后重新提取）
3. **语义化**：提取丰富的语义化信息（type、label、placeholder、options等）
4. **性能**：大页面DOM提取和处理的性能

---

## 二、技术方案对比

### 2.1 方案一：纯浏览器原生API（推荐 ⭐）

**核心思路**：
- 使用浏览器原生API（`querySelectorAll`, `getComputedStyle`, `getBoundingClientRect`等）
- 基于**通用规则**识别组件类型（标签名、role、属性等）
- 不依赖特定框架的类名

**优点**：
- ✅ **通用性强**：支持所有框架和技术栈
- ✅ **维护成本低**：无需为每个框架单独适配
- ✅ **性能好**：原生API性能优秀
- ✅ **实时性强**：每次调用都是实时获取

**缺点**：
- ⚠️ 需要设计通用的组件识别规则
- ⚠️ 某些复杂组件（如自定义下拉框）可能需要特殊处理

**实现示例**：
```javascript
// 通用组件类型识别
function detectElementType(element) {
    const tagName = element.tagName.toLowerCase();
    const role = element.getAttribute('role');
    const type = element.getAttribute('type');
    
    // 基于标签名和属性的通用规则
    if (tagName === 'input') {
        if (type === 'text' || type === 'password' || type === 'email') {
            return '输入框';
        } else if (type === 'button' || type === 'submit') {
            return '按钮';
        } else if (type === 'checkbox') {
            return '复选框';
        } else if (type === 'radio') {
            return '单选框';
        }
    } else if (tagName === 'button') {
        return '按钮';
    } else if (tagName === 'select') {
        return '下拉框';
    } else if (tagName === 'textarea') {
        return '文本域';
    } else if (tagName === 'a' && element.href) {
        return '链接';
    }
    
    // 基于ARIA role
    if (role === 'button') return '按钮';
    if (role === 'link') return '链接';
    if (role === 'tab') return 'Tab标签页';
    if (role === 'menuitem') return '菜单项';
    if (role === 'dialog') return '对话框';
    
    // 基于可交互性判断
    if (element.onclick || element.getAttribute('onclick')) {
        return '按钮';
    }
    
    return null; // 不可交互元素
}
```

### 2.2 方案二：Accessibility Tree (a11y)

**核心思路**：
- 使用浏览器的Accessibility Tree获取语义化信息
- 通过 `element.role`、`element.ariaLabel`、`element.ariaLabelledBy` 等获取信息

**优点**：
- ✅ 语义化信息丰富
- ✅ 浏览器原生支持
- ✅ 通用性强

**缺点**：
- ⚠️ 不是所有元素都有完整的a11y信息
- ⚠️ 需要浏览器支持
- ⚠️ 某些自定义组件可能缺少a11y信息

**实现示例**：
```javascript
// 使用Accessibility API
function getAccessibilityInfo(element) {
    const role = element.getAttribute('role') || 
                 element.tagName.toLowerCase(); // 降级到标签名
    
    const label = element.getAttribute('aria-label') ||
                  element.getAttribute('aria-labelledby') ||
                  findLabel(element);
    
    return {
        role,
        label,
        // ... 其他a11y信息
    };
}
```

### 2.3 方案三：混合方案（推荐 ⭐⭐⭐）

**核心思路**：
- **主要使用浏览器原生API**：通用组件识别
- **辅助使用Accessibility API**：获取语义化信息
- **智能降级**：原生组件优先，自定义组件降级处理
- **实时获取**：每次操作后重新提取DOM

**优点**：
- ✅ **最佳通用性**：结合两种方案的优势
- ✅ **智能识别**：优先使用通用规则，降级到框架特定规则
- ✅ **实时性强**：每次调用都是实时获取
- ✅ **可扩展性**：易于添加新的识别规则

**缺点**：
- ⚠️ 实现复杂度稍高
- ⚠️ 需要设计合理的降级策略

---

## 三、推荐方案：混合方案（浏览器原生API + Accessibility API）

### 3.1 核心设计

```javascript
/**
 * 通用DOM处理引擎
 * 基于浏览器原生API，支持所有Web框架
 */
async function extractDOM(page, strategy = 'interactive') {
    return await page.evaluate((strategy) => {
        /**
         * 通用组件类型识别
         * 基于标签名、role、属性等通用规则
         */
        function detectElementType(element) {
            const tagName = element.tagName.toLowerCase();
            const role = element.getAttribute('role');
            const type = element.getAttribute('type');
            const contentEditable = element.contentEditable === 'true';
            
            // 1. 基于标签名识别（最通用）
            switch (tagName) {
                case 'input':
                    if (['text', 'password', 'email', 'number', 'tel', 'url', 'search'].includes(type)) {
                        return '输入框';
                    } else if (type === 'button' || type === 'submit') {
                        return '按钮';
                    } else if (type === 'checkbox') {
                        return '复选框';
                    } else if (type === 'radio') {
                        return '单选框';
                    } else if (type === 'file') {
                        return '文件上传';
                    } else if (type === 'date' || type === 'datetime-local') {
                        return '日期控件';
                    }
                    break;
                case 'button':
                    return '按钮';
                case 'select':
                    return '下拉框';
                case 'textarea':
                    return '文本域';
                case 'a':
                    if (element.href) return '链接';
                    break;
                case 'img':
                    return '图片';
            }
            
            // 2. 基于ARIA role识别（语义化）
            if (role) {
                const roleMap = {
                    'button': '按钮',
                    'link': '链接',
                    'tab': 'Tab标签页',
                    'menuitem': '菜单项',
                    'dialog': '对话框',
                    'textbox': '输入框',
                    'combobox': '下拉框',
                    'checkbox': '复选框',
                    'radio': '单选框',
                };
                if (roleMap[role]) return roleMap[role];
            }
            
            // 3. 基于可交互性判断
            if (contentEditable) return '可编辑文本';
            if (element.onclick || element.getAttribute('onclick')) {
                return '按钮';
            }
            if (element.href && tagName === 'a') return '链接';
            
            // 4. 基于常见交互模式
            const hasClickHandler = element.onclick || 
                                   element.getAttribute('onclick') ||
                                   element.getAttribute('@click') || // Vue
                                   element.getAttribute('(click)'); // Angular
            if (hasClickHandler && tagName === 'div' || tagName === 'span') {
                return '按钮';
            }
            
            return null; // 不可交互元素
        }
        
        /**
         * 查找关联的label元素
         * 支持多种方式：for属性、父级label、aria-labelledby等
         */
        function findLabel(element) {
            // 方式1：通过for属性
            if (element.id) {
                const label = document.querySelector(`label[for="${element.id}"]`);
                if (label) return getTextContent(label);
            }
            
            // 方式2：查找父级label
            const parentLabel = element.closest('label');
            if (parentLabel) return getTextContent(parentLabel);
            
            // 方式3：通过aria-labelledby
            const labelledBy = element.getAttribute('aria-labelledby');
            if (labelledBy) {
                const labelEl = document.getElementById(labelledBy);
                if (labelEl) return getTextContent(labelEl);
            }
            
            // 方式4：通过aria-label
            const ariaLabel = element.getAttribute('aria-label');
            if (ariaLabel) return ariaLabel;
            
            // 方式5：查找前面的label元素（常见于表单）
            let prev = element.previousElementSibling;
            while (prev) {
                if (prev.tagName.toLowerCase() === 'label') {
                    return getTextContent(prev);
                }
                prev = prev.previousElementSibling;
            }
            
            // 方式6：查找父级容器中的label（常见于Ant Design、Element UI）
            const formItem = element.closest('.ant-form-item, .el-form-item, [class*="form-item"]');
            if (formItem) {
                const label = formItem.querySelector('label, .ant-form-item-label, .el-form-item__label');
                if (label) return getTextContent(label);
            }
            
            return null;
        }
        
        /**
         * 提取下拉框选项
         * 支持原生select和自定义下拉框
         */
        function extractOptions(element) {
            const options = [];
            
            // 原生select
            if (element.tagName.toLowerCase() === 'select') {
                Array.from(element.options).forEach(opt => {
                    options.push({
                        text: opt.text.trim(),
                        value: opt.value
                    });
                });
                return options;
            }
            
            // 自定义下拉框（需要特殊处理）
            // 这里可以尝试查找下拉菜单元素
            // 但为了通用性，可能需要在实际操作时动态获取
            
            return options;
        }
        
        /**
         * 获取元素文本内容
         */
        function getTextContent(element) {
            if (!element) return null;
            // 获取直接文本节点
            return Array.from(element.childNodes)
                .filter(node => node.nodeType === Node.TEXT_NODE)
                .map(node => node.textContent.trim())
                .join(' ')
                .trim() || null;
        }
        
        /**
         * 判断元素是否可见
         */
        function isVisible(element) {
            const rect = element.getBoundingClientRect();
            const style = window.getComputedStyle(element);
            
            return rect.width > 0 && 
                   rect.height > 0 &&
                   style.display !== 'none' &&
                   style.visibility !== 'hidden' &&
                   style.opacity !== '0';
        }
        
        /**
         * 判断元素是否可点击
         */
        function isClickable(element, type) {
            if (element.disabled || element.getAttribute('disabled') === 'true') {
                return false;
            }
            
            const clickableTypes = ['按钮', '链接', 'Tab标签页', '菜单项', '下拉框', '复选框', '单选框'];
            return clickableTypes.includes(type);
        }
        
        /**
         * 判断元素是否可编辑
         */
        function isEditable(element) {
            if (element.contentEditable === 'true') return true;
            const tagName = element.tagName.toLowerCase();
            return (tagName === 'input' || tagName === 'textarea') && 
                   !element.disabled && 
                   !element.readOnly;
        }
        
        /**
         * 生成XPath
         */
        function getXPath(element) {
            if (element.id) {
                return `//*[@id="${element.id}"]`;
            }
            
            const parts = [];
            let current = element;
            
            while (current && current.nodeType === Node.ELEMENT_NODE) {
                let index = 1;
                let sibling = current.previousElementSibling;
                
                while (sibling) {
                    if (sibling.tagName === current.tagName) {
                        index++;
                    }
                    sibling = sibling.previousElementSibling;
                }
                
                const tagName = current.tagName.toLowerCase();
                parts.unshift(`${tagName}[${index}]`);
                current = current.parentElement;
            }
            
            return '/' + parts.join('/');
        }
        
        /**
         * 注入data-test-id唯一标识（确定性生成）
         * 
         * 关键设计：
         * 1. 在DOM提取之前注入，确保提取时能获取到
         * 2. 基于元素的稳定特征生成确定性ID，确保DOM无变化时ID一致
         * 3. 支持缓存和直接使用场景
         * 
         * 生成算法：
         * - 基于元素的稳定特征（标签名、位置、属性等）生成哈希值
         * - 确保相同元素在DOM无变化时生成相同的ID
         * - 格式：test-{哈希值}，如：test-a1b2c3d4
         */
        function injectDataTestId(element, index) {
            // 检查是否已存在data-test-id（可能是之前注入的）
            const existingId = element.getAttribute('data-test-id');
            if (existingId) {
                // 验证现有ID是否仍然有效（基于元素特征验证）
                if (validateDataTestId(element, existingId)) {
                    return existingId;  // 使用现有ID，保持一致性
                }
                // 如果验证失败，重新生成
                element.removeAttribute('data-test-id');
            }
            
            // 生成确定性ID（基于元素的稳定特征）
            const dataTestId = generateDeterministicId(element, index);
            element.setAttribute('data-test-id', dataTestId);
            
            return dataTestId;
        }
        
        /**
         * 生成确定性ID（基于元素稳定特征）
         * 
         * 算法：
         * 1. 收集元素的稳定特征（标签名、位置、关键属性等）
         * 2. 生成特征字符串
         * 3. 计算哈希值（确保一致性）
         * 4. 返回格式化的ID
         */
        function generateDeterministicId(element, index) {
            // 收集稳定特征
            const features = {
                tag: element.tagName.toLowerCase(),
                id: element.id || '',
                // 使用稳定的类名（排序后取前3个）
                classes: Array.from(element.classList).sort().slice(0, 3).join(','),
                // 使用稳定的属性（id、name、type等）
                attributes: [
                    element.getAttribute('id'),
                    element.getAttribute('name'),
                    element.getAttribute('type'),
                    element.getAttribute('role')
                ].filter(Boolean).join(','),
                // 使用相对位置（基于父元素和兄弟元素）
                position: getElementPosition(element),
                // 使用文本内容的前20个字符（如果存在）
                text: (element.textContent || '').trim().substring(0, 20)
            };
            
            // 生成特征字符串
            const featureString = JSON.stringify(features);
            
            // 计算哈希值（简单哈希算法，确保一致性）
            const hash = simpleHash(featureString);
            
            // 返回格式化的ID
            return `test-${hash}`;
        }
        
        /**
         * 获取元素的相对位置（用于生成确定性ID）
         * 
         * 位置信息包括：
         * - 在父元素中的索引
         * - 父元素的特征（标签名、类名等）
         */
        function getElementPosition(element) {
            const parent = element.parentElement;
            if (!parent) return 'root';
            
            // 获取在父元素中的索引
            const siblings = Array.from(parent.children);
            const index = siblings.indexOf(element);
            
            // 获取父元素的特征
            const parentTag = parent.tagName.toLowerCase();
            const parentClasses = Array.from(parent.classList).sort().slice(0, 2).join(',');
            
            return `${parentTag}:${parentClasses}:${index}`;
        }
        
        /**
         * 简单哈希算法（确保一致性）
         * 
         * 使用字符串的字符码和位置生成哈希值
         */
        function simpleHash(str) {
            let hash = 0;
            for (let i = 0; i < str.length; i++) {
                const char = str.charCodeAt(i);
                hash = ((hash << 5) - hash) + char;
                hash = hash & hash; // Convert to 32bit integer
            }
            // 转换为正数并格式化为8位十六进制
            return Math.abs(hash).toString(16).substring(0, 8).padStart(8, '0');
        }
        
        /**
         * 验证data-test-id是否仍然有效
         * 
         * 基于当前元素特征验证ID是否匹配
         */
        function validateDataTestId(element, existingId) {
            // 提取ID中的哈希值
            const hashMatch = existingId.match(/^test-([a-f0-9]+)$/);
            if (!hashMatch) return false;
            
            // 重新计算当前元素的ID
            const currentId = generateDeterministicId(element, 0);
            
            // 比较是否一致
            return currentId === existingId;
        }
        
        /**
         * 提取元素信息
         */
        function extractElementInfo(element, index) {
            const type = detectElementType(element);
            if (!type) return null; // 不可交互元素，跳过
            
            const tagName = element.tagName.toLowerCase();
            const classList = Array.from(element.classList);
            const attributes = {};
            Array.from(element.attributes).forEach(attr => {
                attributes[attr.name] = attr.value;
            });
            
            // 注入data-test-id唯一标识（优先执行）
            const dataTestId = injectDataTestId(element, index);
            // 确保attributes中包含data-test-id
            attributes['data-test-id'] = dataTestId;
            
            const label = findLabel(element);
            const placeholder = element.getAttribute('placeholder') || null;
            const value = element.value || element.textContent || null;
            const options = extractOptions(element);
            
            const rect = element.getBoundingClientRect();
            const isVisible = rect.width > 0 && rect.height > 0;
            const isClickable = isClickable(element, type);
            const isEditable = isEditable(element);
            
            // 查找父元素ID（用于向上查找）
            const parent = element.parentElement;
            const parentId = parent?.getAttribute('data-test-id') || null;
            
            return {
                tagName,
                className: classList,
                type,
                subtype: [],
                text: label || placeholder || getTextContent(element) || null,
                textContent: getTextContent(element) || null,
                value,
                placeholder,
                label,
                readonly: element.hasAttribute('readonly') || element.readOnly,
                dataTestId,  // 注入的唯一标识
                iframe: false, // 需要判断是否在iframe中
                state: {
                    isVisible,
                    isClickable,
                    isEditable,
                    isNavigatable: tagName === 'a' && element.href ? true : false
                },
                options,
                context: {
                    iframeId: null,
                    parentId,
                    backendNodeId: index
                },
                xpath: getXPath(element),
                meta: {
                    index,
                    timestamp: new Date().toISOString()
                }
            };
        }
        
        /**
         * 应用元素高亮标记
         * 为提取的元素添加高亮边框和标签
         */
        function applyElementHighlight(element, index, highlightEnabled) {
            if (!highlightEnabled) return;
            
            try {
                // 生成唯一ID
                const dataTestId = `test-${Math.random().toString(36).slice(2, 10)}`;
                element.setAttribute('data-test-id', dataTestId);
                
                // 根据元素类型选择颜色
                const tagName = element.tagName.toLowerCase();
                const colors = {
                    'button': '#FF6B6B',      // 红色
                    'input': '#4ECDC4',      // 青色
                    'select': '#45B7D1',     // 蓝色
                    'a': '#96CEB4',          // 绿色
                    'textarea': '#FF8C42',   // 橙色
                    'default': '#DDA0DD'     // 紫色
                };
                const color = colors[tagName] || colors['default'];
                
                // 添加高亮样式
                const rect = element.getBoundingClientRect();
                const highlight = document.createElement('div');
                highlight.setAttribute('data-highlight-id', dataTestId);
                highlight.style.cssText = `
                    position: absolute;
                    left: ${rect.left + window.scrollX}px;
                    top: ${rect.top + window.scrollY}px;
                    width: ${rect.width}px;
                    height: ${rect.height}px;
                    border: 2px solid ${color};
                    outline: 2px dashed ${color};
                    outline-offset: -2px;
                    background: transparent;
                    pointer-events: none;
                    z-index: 2147483647;
                    box-sizing: content-box;
                `;
                
                // 添加标签（显示索引）
                const label = document.createElement('div');
                label.textContent = index;
                label.style.cssText = `
                    position: absolute;
                    top: -20px;
                    left: 0;
                    background-color: ${color};
                    color: white;
                    padding: 2px 6px;
                    font-size: 11px;
                    font-weight: bold;
                    border-radius: 3px;
                    white-space: nowrap;
                    z-index: 2147483648;
                `;
                highlight.appendChild(label);
                
                // 添加到高亮容器
                let container = document.getElementById('dom-highlight-container');
                if (!container) {
                    container = document.createElement('div');
                    container.id = 'dom-highlight-container';
                    container.style.cssText = `
                        position: absolute;
                        top: 0;
                        left: 0;
                        width: 100vw;
                        height: 100vh;
                        pointer-events: none;
                        z-index: 2147483646;
                    `;
                    document.body.appendChild(container);
                }
                container.appendChild(highlight);
            } catch (e) {
                console.warn('高亮元素失败:', e);
            }
        }
        
        /**
         * 清理之前的高亮标记
         * 注意：不清理data-test-id，因为需要用于元素定位
         */
        function cleanupHighlights() {
            const container = document.getElementById('dom-highlight-container');
            if (container) {
                container.remove();
            }
            // 注意：不清理data-test-id属性
            // data-test-id需要在元素存在期间保持，用于元素定位
            // 下次DOM提取时会重新生成新的data-test-id
        }
        
        /**
         * 主提取函数
         */
        function extractDOM(strategy, highlightEnabled) {
            // 清理之前的高亮
            cleanupHighlights();
            
            const result = [];
            let index = 0;
            
            // 根据策略选择选择器
            let selector = '*';
            if (strategy === 'interactive') {
                // 可交互元素选择器（通用）
                selector = [
                    'a[href]',
                    'button',
                    'input',
                    'select',
                    'textarea',
                    '[role="button"]',
                    '[role="link"]',
                    '[role="tab"]',
                    '[role="menuitem"]',
                    '[role="textbox"]',
                    '[role="combobox"]',
                    '[tabindex]:not([tabindex="-1"])',
                    '[onclick]',
                    '[contenteditable="true"]'
                ].join(', ');
            }
            
            const elements = document.querySelectorAll(selector);
            
            for (const element of elements) {
                // 跳过不可见元素
                const rect = element.getBoundingClientRect();
                if (rect.width === 0 || rect.height === 0) continue;
                if (rect.top > window.innerHeight + 2000) continue; // 视口外
                
                const info = extractElementInfo(element, index);
                if (info) {
                    // 应用高亮标记（如果启用）
                    applyElementHighlight(element, index, highlightEnabled);
                    
                    result.push(info);
                    index++;
                }
            }
            
            return result;
        }
        
        return extractDOM(strategy, highlightEnabled);
    }, strategy, highlightEnabled);
}
```

### 3.2 关键设计点

1. **通用组件识别**：
   - 优先使用标签名（最通用）
   - 其次使用ARIA role（语义化）
   - 最后使用可交互性判断（降级）

2. **Label查找**：
   - 支持多种方式：for属性、父级label、aria-labelledby、aria-label
   - 支持框架特定的label查找（Ant Design、Element UI等）

3. **下拉框选项提取**：
   - 原生select：直接提取options
   - 自定义下拉框：可能需要在实际操作时动态获取

4. **实时性保证**：
   - 每次调用 `page.evaluate()` 都是实时执行
   - 不缓存DOM状态，确保获取最新状态

---

## 四、实现建议

### 4.1 在Playwright中实现

```python
class DOMProcessingEngine:
    """DOM处理引擎（基于浏览器原生API）"""
    
    def __init__(self, highlight_elements: bool = True):
        """
        初始化DOM处理引擎
        
        Args:
            highlight_elements: 是否启用元素高亮（从配置文件读取）
        """
        self.highlight_elements = highlight_elements
    
    async def process(
        self, 
        page: Page, 
        strategy: DOMStrategy = DOMStrategy.INTERACTIVE,
        max_elements: int = 1000
    ) -> DOMState:
        """
        实时提取DOM状态
        
        注意：每次调用都是实时获取，不缓存
        
        Args:
            page: Playwright Page对象
            strategy: DOM处理策略
            max_elements: 最大元素数量
        """
        # 加载通用DOM提取脚本
        dom_script = self._load_dom_extraction_script()
        
        # 实时执行（每次都是最新状态）
        # 传递高亮配置
        elements_data = await page.evaluate(
            dom_script, 
            strategy.value,
            self.highlight_elements  # 传递高亮配置
        )
        
        # 转换为DOMState
        return self._build_dom_state(elements_data)
```

### 4.2 data-test-id注入功能

**功能说明**：
- **唯一标识注入**：在DOM提取之前，为每个可交互元素注入唯一的`data-test-id`属性
  - **注入时机**：在DOM提取之前注入，确保提取时能获取到
  - **格式**：`data-test-id="test-{哈希值}"`（如：`data-test-id="test-a1b2c3d4"`）
  - **确定性生成**：基于元素的稳定特征（标签名、位置、属性等）生成哈希值
  - **一致性保证**：DOM无变化时，多次提取生成相同的ID，支持缓存和直接使用
  - **持久性**：在元素存在期间保持，如果元素特征未变化，ID保持不变
  - **实时性**：每次DOM提取都是实时注入，但基于稳定特征确保一致性

**生成算法**：
1. **收集稳定特征**：
   - 标签名（tagName）
   - ID属性（如果有）
   - 稳定的类名（排序后取前3个）
   - 关键属性（id、name、type、role等）
   - 相对位置（基于父元素和兄弟元素）
   - 文本内容（前20个字符，如果存在）

2. **生成特征字符串**：将特征组合成JSON字符串

3. **计算哈希值**：使用简单哈希算法计算8位十六进制哈希值

4. **格式化ID**：`test-{哈希值}`

**一致性保证**：
- 相同元素（特征未变化）在多次提取时生成相同的ID
- 支持缓存机制：可以缓存ID与元素的映射关系
- 支持直接使用：如果元素已存在data-test-id且验证有效，直接使用

**定位优先级**：
- **优先级1**：`data-test-id`（最稳定、最准确）
  - 定位方式：`[data-test-id="test-abc123"]`
  - 置信度：0.98（最高）
- **优先级2**：CSS选择器（id、class等）
- **优先级3**：XPath
- **优先级4**：元素索引、文本定位器

**优势**：
- ✅ **提高定位稳定性**：不依赖可能变化的CSS选择器
- ✅ **提高定位准确性**：唯一标识，避免误匹配
- ✅ **提高执行效率**：直接通过`data-test-id`定位，无需复杂的CSS/XPath解析
- ✅ **实时性保证**：每次DOM提取都重新注入，确保与页面状态一致

**实现位置**：
- DOM提取时注入：在 `DOMProcessingEngine.process()` 中实现
- 定位器生成：在 `RecognitionEngine._generate_locators()` 中优先使用
- 定位器解析：在 `ExecutionEngine._resolve_locator()` 中优先解析

### 4.3 元素高亮功能

**功能说明**：
- **DOM提取时高亮**：在DOM提取过程中，为提取的可交互元素添加高亮标记
  - 高亮方式：为元素添加边框、标签（显示元素索引或data-test-id）
  - 高亮样式：不同元素类型使用不同颜色（按钮-红色、输入框-青色、链接-绿色等）
  - 高亮容器：使用固定定位的容器，不影响页面布局
- **执行操作时高亮**：在执行操作前，临时高亮显示目标元素
  - 高亮时机：在执行点击、输入等操作前
  - 高亮样式：红色边框、橙色轮廓、黄色背景
  - 高亮持续时间：可配置（默认800ms）

**配置控制**：
- 通过配置文件 `"全局配置": { "元素高亮": true/false }` 控制是否启用
- 默认值：`true`（启用）
- 配置优先级：配置文件 > 代码默认值

**实现位置**：
- DOM提取时高亮：在 `DOMProcessingEngine.process()` 中实现
- 执行操作时高亮：在 `ExecutionEngine.execute()` 中实现

### 4.4 优势

1. **通用性**：✅ 支持所有Web框架
2. **实时性**：✅ 每次调用都是实时获取
3. **维护性**：✅ 无需为每个框架单独适配
4. **性能**：✅ 浏览器原生API性能优秀
5. **可扩展性**：✅ 易于添加新的识别规则
6. **定位稳定性**：✅ data-test-id注入提高定位稳定性和准确性
7. **调试友好**：✅ 元素高亮功能便于调试和验证

---

## 五、总结

**推荐方案**：**混合方案（浏览器原生API + Accessibility API）**

**核心优势**：
- ✅ **最佳通用性**：不依赖特定框架
- ✅ **实时性强**：每次操作后重新提取
- ✅ **维护成本低**：无需为每个框架单独适配
- ✅ **可扩展性强**：易于添加新的识别规则

**实施建议**：
1. 优先使用浏览器原生API进行通用识别
2. 辅助使用Accessibility API获取语义化信息
3. 对于复杂组件（如自定义下拉框），可以在实际操作时动态获取选项
4. 保持实时性：每次操作后都重新提取DOM
5. **实现元素高亮功能**：
   - DOM提取时：为提取的元素添加高亮标记（边框、标签）
   - 执行操作时：在执行前临时高亮目标元素
   - 通过配置文件控制是否启用高亮功能

---

**最后更新**：2025-11-21

