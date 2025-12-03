"""
DOM提取器

基于浏览器原生API的通用DOM提取脚本
实现三层漏斗策略：通用规则 → LLM辅助 → 自定义组件库
"""

# DOM提取的JavaScript脚本（三层漏斗策略）
DOM_EXTRACTION_SCRIPT = """
(strategy, maxElements, highlightEnabled, componentLibraryRules) => {
    /**
     * 增强型哈希算法（减少碰撞概率）
     */
    function enhancedHash(str) {
        let hash = 0n;
        const prime = 1099511628211n; // 大质数
        const mod = 2n ** 64n;
        
        for (let i = 0; i < str.length; i++) {
            const char = str.charCodeAt(i);
            hash = (hash * prime + BigInt(char)) % mod;
        }
        
        // 转换为16进制，确保16位长度
        return hash.toString(16).padStart(16, '0');
    }
    
    /**
     * 获取元素的完整路径（包含Shadow DOM层次）
     */
    function getElementFullPath(element) {
        const path = [];
        let current = element;
        
        // 向上遍历DOM树，包括Shadow DOM边界
        while (current) {
            // 获取当前元素的局部路径信息
            let localPath = '';
            
            if (current.nodeType === Node.DOCUMENT_FRAGMENT_NODE) {
                // 处理Shadow DOM根节点
                const host = current.host;
                if (host) {
                    localPath = `[shadow]${host.tagName.toLowerCase()}`;
                    current = host.parentNode;
                } else {
                    break; // 到达文档根
                }
            } else if (current.nodeType === Node.ELEMENT_NODE) {
                // 处理普通元素
                const tagName = current.tagName.toLowerCase();
                
                // 计算兄弟索引
                let siblingIndex = 0;
                let sibling = current.previousElementSibling;
                while (sibling) {
                    if (sibling.tagName === current.tagName) {
                        siblingIndex++;
                    }
                    sibling = sibling.previousElementSibling;
                }
                
                // 获取主要类名（最多3个，排序后）
                const mainClasses = Array.from(current.classList)
                    .filter(cls => !cls.includes('-')) // 排除动态生成的类名
                    .sort()
                    .slice(0, 3)
                    .join(',');
                
                localPath = `${tagName}${mainClasses ? `:${mainClasses}` : ''}:${siblingIndex}`;
                current = current.parentNode;
            } else {
                break; // 到达文档根或非元素节点
            }
            
            path.unshift(localPath);
        }
        
        // 添加根标识
        if (path.length === 0) {
            path.push('root');
        }
        
        return path.join('>');
    }
    
    /**
     * 生成确定性ID（基于元素稳定特征，优化版本）
     */
    function generateDeterministicId(element, index) {
        // 收集稳定特征
        const tagName = element.tagName.toLowerCase();
        const elementId = element.id || '';
        const elementType = detectElementTypeGeneric(element)?.type || 'unknown';
        
        // 收集关键属性（增强稳定性）
        const keyAttributes = {};
        const stableAttributes = ['id', 'name', 'type', 'role', 'data-testid', 'data-test-id', 'aria-label'];
        stableAttributes.forEach(key => {
            const value = element.getAttribute(key);
            if (value) keyAttributes[key] = value;
        });
        
        // 获取元素完整路径（包含Shadow DOM层次）
        const fullPath = getElementFullPath(element);
        
        // 提取更稳定的文本特征
        // 优先使用标签文本、aria-label、placeholder等语义化属性
        const semanticText = findLabel(element) || 
                           element.getAttribute('aria-label') || 
                           element.getAttribute('placeholder') || 
                           element.getAttribute('title');
        
        // 仅在没有语义化文本时使用元素内容
        const contentText = semanticText ? 
                           semanticText.trim().substring(0, 30) : 
                           (element.textContent || '').trim().substring(0, 30);
        
        // 生成特征字符串
        const features = {
            tag: tagName,
            type: elementType,
            id: elementId,
            attributes: Object.keys(keyAttributes).sort().map(k => `${k}=${keyAttributes[k]}`).join(','),
            path: fullPath,
            text: contentText
        };
        
        // 使用JSON字符串化，确保顺序一致
        const featureString = JSON.stringify(features);
        
        // 使用增强型哈希算法
        const hashHex = enhancedHash(featureString);
        
        // 生成更具可读性的ID（可选）
        // 格式：test-{type-abbrev}-{hash}
        const typeAbbrev = elementType
            .substring(0, 3)
            .toLowerCase()
            .replace(/[^a-z0-9]/g, '');
        
        return `test-${typeAbbrev}-${hashHex}`;
    }
    
    /**
     * 验证data-test-id是否仍然有效
     */
    function validateDataTestId(element, existingId) {
        const currentId = generateDeterministicId(element, 0);
        return currentId === existingId;
    }
    
    /**
     * 注入data-test-id唯一标识（确定性生成）
     */
    function injectDataTestId(element, index) {
        const existingId = element.getAttribute('data-test-id');
        if (existingId) {
            // 验证现有ID是否仍然有效
            if (validateDataTestId(element, existingId)) {
                return existingId;  // 使用现有ID，保持一致性
            }
            element.removeAttribute('data-test-id');
        }
        
        // 生成确定性ID
        const dataTestId = generateDeterministicId(element, index);
        element.setAttribute('data-test-id', dataTestId);
        return dataTestId;
    }
    
    /**
     * 缓存机制
     */
    const DOM_CACHE = {
        boundingRects: new WeakMap(),
        clientRects: new WeakMap(),
        computedStyles: new WeakMap(),
        clearCache: () => {
            DOM_CACHE.boundingRects = new WeakMap();
            DOM_CACHE.clientRects = new WeakMap();
            DOM_CACHE.computedStyles = new WeakMap();
        }
    };
    
    /**
     * XPath缓存
     */
    const xpathCache = new WeakMap();
    
    /**
     * 获取缓存的bounding rect
     */
    function getCachedBoundingRect(element) {
        if (!element) return null;
        
        if (DOM_CACHE.boundingRects.has(element)) {
            return DOM_CACHE.boundingRects.get(element);
        }
        
        const rect = element.getBoundingClientRect();
        DOM_CACHE.boundingRects.set(element, rect);
        return rect;
    }
    
    /**
     * 获取缓存的client rects
     */
    function getCachedClientRects(element) {
        if (!element) return null;
        
        if (DOM_CACHE.clientRects.has(element)) {
            return DOM_CACHE.clientRects.get(element);
        }
        
        const rects = element.getClientRects();
        DOM_CACHE.clientRects.set(element, rects);
        return rects;
    }
    
    /**
     * 获取缓存的computed style
     */
    function getCachedComputedStyle(element) {
        if (!element) return null;
        
        if (DOM_CACHE.computedStyles.has(element)) {
            return DOM_CACHE.computedStyles.get(element);
        }
        
        const style = window.getComputedStyle(element);
        DOM_CACHE.computedStyles.set(element, style);
        return style;
    }
    
    /**
     * 检查元素是否可见
     */
    function isElementVisible(element) {
        const style = getCachedComputedStyle(element);
        return (
            element.offsetWidth > 0 &&
            element.offsetHeight > 0 &&
            style?.visibility !== "hidden" &&
            style?.display !== "none"
        );
    }
    
    /**
     * 检查元素是否在扩展视口中
     */
    function isInExpandedViewport(element, viewportExpansion = 0) {
        const rects = getCachedClientRects(element);
        
        if (!rects || rects.length === 0) {
            // Fallback to getBoundingClientRect if getClientRects is empty
            const boundingRect = getCachedBoundingRect(element);
            if (!boundingRect || boundingRect.width === 0 || boundingRect.height === 0) {
                return false;
            }
            return !(
                boundingRect.bottom < -viewportExpansion ||
                boundingRect.top > window.innerHeight + viewportExpansion ||
                boundingRect.right < -viewportExpansion ||
                boundingRect.left > window.innerWidth + viewportExpansion
            );
        }
        
        // Check if *any* client rect is within the viewport
        for (const rect of rects) {
            if (rect.width === 0 || rect.height === 0) continue; // Skip empty rects
            
            if (!(
                rect.bottom < -viewportExpansion ||
                rect.top > window.innerHeight + viewportExpansion ||
                rect.right < -viewportExpansion ||
                rect.left > window.innerWidth + viewportExpansion
            )) {
                return true; // Found at least one rect in the viewport
            }
        }
        
        return false; // No rects were found in the viewport
    }
    
    /**
     * 检查元素是否是顶部元素（没有被其他元素遮挡）
     */
    function isTopElement(element) {
        const rects = getCachedClientRects(element);
        
        if (!rects || rects.length === 0) {
            return false; // No geometry, cannot be top
        }
        
        const rect = rects[Math.floor(rects.length / 2)];
        const margin = 5;
        
        // Check multiple points to ensure we catch more cases
        const checkPoints = [
            { x: rect.left + rect.width / 2, y: rect.top + rect.height / 2 }, // Center
            { x: rect.left + margin, y: rect.top + margin }, // Top-left
            { x: rect.right - margin, y: rect.bottom - margin } // Bottom-right
        ];
        
        for (const { x, y } of checkPoints) {
            try {
                const topEl = document.elementFromPoint(x, y);
                if (!topEl) continue;
                
                let current = topEl;
                while (current && current !== document.documentElement) {
                    if (current === element) return true;
                    current = current.parentElement;
                }
            } catch (e) {
                // Ignore errors, continue checking other points
            }
        }
        
        return false;
    }
    
    /**
     * 检查元素是否是交互元素
     */
    function isInteractiveElement(element) {
        if (!element || element.nodeType !== Node.ELEMENT_NODE) {
            return false;
        }
        
        // Cache the tagName and style lookups
        const tagName = element.tagName.toLowerCase();
        const style = getCachedComputedStyle(element);
        
        // Define interactive cursors
        const interactiveCursors = new Set([
            'pointer',    // Link/clickable elements
            'move',       // Movable elements
            'text',       // Text selection
            'grab',       // Grabbable elements
            'grabbing',   // Currently grabbing
            'cell',       // Table cell selection
            'copy',       // Copy operation
            'alias',      // Alias creation
            'all-scroll', // Scrollable content
            'col-resize', // Column resize
            'context-menu', // Context menu available
            'crosshair',  // Precise selection
            'e-resize',   // East resize
            'ew-resize',  // East-west resize
            'help',       // Help available
            'n-resize',   // North resize
            'ne-resize',  // Northeast resize
            'nesw-resize', // Northeast-southwest resize
            'ns-resize',  // North-south resize
            'nw-resize',  // Northwest resize
            'nwse-resize', // Northwest-southeast resize
            'row-resize', // Row resize
            's-resize',   // South resize
            'se-resize',  // Southeast resize
            'sw-resize',   // Southwest resize
            'vertical-text', // Vertical text selection
            'w-resize',   // West resize
            'zoom-in',    // Zoom in
            'zoom-out'    // Zoom out
        ]);
        
        // Define non-interactive cursors
        const nonInteractiveCursors = new Set([
            'not-allowed', // Action not allowed
            'no-drop',     // Drop not allowed
            'wait',        // Processing
            'progress',    // In progress
            'initial',     // Initial value
            'inherit'      // Inherited value
        ]);
        
        /**
         * Checks if an element has an interactive pointer.
         */
        function doesElementHaveInteractivePointer(element) {
            if (element.tagName.toLowerCase() === "html") return false;
            
            if (style?.cursor && interactiveCursors.has(style.cursor)) return true;
            
            return false;
        }
        
        let isInteractiveCursor = doesElementHaveInteractivePointer(element);
        
        // Quick check for interactive cursor
        if (isInteractiveCursor) {
            return true;
        }
        
        // Check for explicit interactive elements
        const interactiveElements = new Set([
            "a",          // Links
            "button",     // Buttons
            "input",      // All input types (text, checkbox, radio, etc.)
            "select",     // Dropdown menus
            "textarea",   // Text areas
            "details",    // Expandable details
            "summary",    // Summary element (clickable part of details)
            "label",      // Form labels (often clickable)
            "option",     // Select options
            "optgroup",   // Option groups
            "fieldset",   // Form fieldsets (can be interactive with legend)
            "legend",     // Fieldset legends
        ]);
        
        // Define explicit disable attributes and properties
        const explicitDisableTags = new Set([
            'disabled',           // Standard disabled attribute
            'readonly',          // Read-only state
        ]);
        
        if (interactiveElements.has(tagName)) {
            // Check for non-interactive cursor
            if (style?.cursor && nonInteractiveCursors.has(style.cursor)) {
                return false;
            }
            
            // Check for explicit disable attributes
            for (const disableTag of explicitDisableTags) {
                if (element.hasAttribute(disableTag) ||
                    element.getAttribute(disableTag) === 'true' ||
                    element.getAttribute(disableTag) === '') {
                    return false;
                }
            }
            
            // Check for disabled property on form elements
            if (element.disabled) {
                return false;
            }
            
            // Check for readonly property on form elements
            if (element.readOnly) {
                return false;
            }
            
            return true;
        }
        
        const role = element.getAttribute("role");
        
        // Check for contenteditable attribute
        if (element.getAttribute("contenteditable") === "true" || element.isContentEditable) {
            return true;
        }
        
        // Check for dropdown interactive elements
        if (element.classList && (
            element.classList.contains("button") ||
            element.classList.contains('dropdown-toggle') ||
            element.getAttribute('data-index') ||
            element.getAttribute('data-toggle') === 'dropdown' ||
            element.getAttribute('aria-haspopup') === 'true'
        )) {
            return true;
        }
        
        const interactiveRoles = new Set([
            'button',           // Directly clickable element
            'menu',            // Menu container (ARIA menus)
            'menubar',         // Menu bar container
            'menuitem',        // Clickable menu item
            'menuitemradio',   // Radio-style menu item (selectable)
            'menuitemcheckbox', // Checkbox-style menu item (toggleable)
            'radio',           // Radio button (selectable)
            'checkbox',        // Checkbox (toggleable)
            'tab',             // Tab (clickable to switch content)
            'switch',          // Toggle switch (clickable to change state)
            'slider',          // Slider control (draggable)
            'spinbutton',      // Number input with up/down controls
            'combobox',        // Dropdown with text input
            'searchbox',       // Search input field
            'textbox',         // Text input field
            'listbox',         // Selectable list
            'option',          // Selectable option in a list
            'scrollbar'        // Scrollable control
        ]);
        
        // Check for interactive roles
        if (role && interactiveRoles.has(role)) {
            return true;
        }
        
        // Check for event listeners
        try {
            // Check common event attributes
            const commonMouseAttrs = ['onclick', 'onmousedown', 'onmouseup', 'ondblclick'];
            for (const attr of commonMouseAttrs) {
                if (element.hasAttribute(attr) || typeof element[attr] === 'function') {
                    return true;
                }
            }
        } catch (e) {
            // If checking listeners fails, rely on other checks
        }
        
        return false;
    }
    
    /**
     * 快速检查元素是否可能是交互元素
     */
    function isInteractiveCandidate(element) {
        if (!element || element.nodeType !== Node.ELEMENT_NODE) return false;
        
        const tagName = element.tagName.toLowerCase();
        
        // Fast-path for common interactive elements
        const interactiveElements = new Set([
            "a", "button", "input", "select", "textarea", "details", "summary", "label"
        ]);
        
        if (interactiveElements.has(tagName)) return true;
        
        // Quick attribute checks without getting full lists
        const hasQuickInteractiveAttr = element.hasAttribute("onclick") ||
            element.hasAttribute("role") ||
            element.hasAttribute("tabindex") ||
            element.hasAttribute("aria-") ||
            element.hasAttribute("data-action") ||
            element.getAttribute("contenteditable") === "true";
        
        return hasQuickInteractiveAttr;
    }
    
    /**
     * 通用组件类型识别（第一层：通用规则）
     */
    function detectElementTypeGeneric(element) {
        const tagName = element.tagName.toLowerCase();
        const role = element.getAttribute('role');
        const type = element.getAttribute('type');
        const contentEditable = element.contentEditable === 'true';
        const classList = Array.from(element.classList || []);
        
        // 1. 基于标签名识别（最通用）
        switch (tagName) {
            case 'input':
                if (['text', 'password', 'email', 'number', 'tel', 'url', 'search'].includes(type)) {
                    return { type: '输入框', confidence: 0.9 };
                } else if (type === 'button' || type === 'submit') {
                    return { type: '按钮', confidence: 0.9 };
                } else if (type === 'checkbox') {
                    return { type: '复选框', confidence: 0.9 };
                } else if (type === 'radio') {
                    return { type: '单选框', confidence: 0.9 };
                } else if (type === 'file') {
                    return { type: '文件上传', confidence: 0.9 };
                } else if (type === 'date' || type === 'datetime-local') {
                    return { type: '日期控件', confidence: 0.9 };
                }
                break;
            case 'button':
                return { type: '按钮', confidence: 0.9 };
            case 'select':
                return { type: '下拉框', confidence: 0.9 };
            case 'textarea':
                return { type: '文本域', confidence: 0.9 };
            case 'a':
                if (element.href) return { type: '链接', confidence: 0.9 };
                break;
            case 'img':
                return { type: '图片', confidence: 0.8 };
        }
        
        // 2. 基于ARIA role识别（语义化）
        if (role) {
            const roleMap = {
                'button': { type: '按钮', confidence: 0.85 },
                'link': { type: '链接', confidence: 0.85 },
                'tab': { type: 'Tab标签页', confidence: 0.85 },
                'menuitem': { type: '菜单项', confidence: 0.85 },
                'dialog': { type: '对话框', confidence: 0.85 },
                'textbox': { type: '输入框', confidence: 0.85 },
                'combobox': { type: '下拉框', confidence: 0.85 },
                'checkbox': { type: '复选框', confidence: 0.85 },
                'radio': { type: '单选框', confidence: 0.85 },
            };
            if (roleMap[role]) return roleMap[role];
        }
        
        // 3. 基于可交互性判断
        if (contentEditable) return { type: '可编辑文本', confidence: 0.7 };
        if (element.onclick || element.getAttribute('onclick')) {
            return { type: '按钮', confidence: 0.7 };
        }
        if (element.href && tagName === 'a') return { type: '链接', confidence: 0.7 };
        
        // 4. 基于常见交互模式
        const hasClickHandler = element.onclick || 
                               element.getAttribute('onclick') ||
                               element.getAttribute('@click') ||
                               element.getAttribute('(click)');
        if (hasClickHandler && (tagName === 'div' || tagName === 'span')) {
            return { type: '按钮', confidence: 0.6 };
        }
        
        // 5. 基于类名的按钮识别（增强）
        const hasButtonClass = classList.some(cls => 
            cls.toLowerCase().includes('button') || 
            cls.toLowerCase().includes('btn') ||
            cls.toLowerCase().includes('submit') ||
            cls.toLowerCase().includes('login') ||
            cls.toLowerCase().includes('sign') ||
            cls.toLowerCase().includes('confirm')
        );
        
        if (hasButtonClass && (tagName === 'div' || tagName === 'span')) {
            // 检查CSS样式（cursor: pointer）
            const style = getCachedComputedStyle(element);
            const cursor = style.cursor;
            const pointerEvents = style.pointerEvents;
            
            // 如果cursor是pointer且pointer-events不是none，置信度更高
            if (cursor === 'pointer' && pointerEvents !== 'none') {
                return { type: '按钮', confidence: 0.9 };
            }
            
            // 即使没有cursor:pointer，如果类名明确包含button/login，也认为是按钮
            if (classList.some(cls => 
                cls.toLowerCase() === 'button' || 
                cls.toLowerCase() === 'login-button' ||
                cls.toLowerCase().includes('login') && cls.toLowerCase().includes('button')
            )) {
                return { type: '按钮', confidence: 0.9 };
            }
            
            // 其他情况，置信度较高
            return { type: '按钮', confidence: 0.8 };
        }
        
        // 6. 增强的菜单项识别
        const hasMenuClass = classList.some(cls => {
            const clsLower = cls.toLowerCase();
            return clsLower.includes('menu') || 
                   clsLower.includes('nav') || 
                   clsLower.includes('item') ||
                   clsLower.includes('submenu') ||
                   clsLower.includes('title') ||
                   clsLower.includes('header') ||
                   clsLower.includes('content') ||
                   clsLower.includes('management');
        });
        
        // 检查元素是否有菜单相关的角色
        const elementRole = element.getAttribute('role');
        const isMenuRole = elementRole === 'menuitem' || elementRole === 'menu' || elementRole === 'tab' || elementRole === 'tablist';
        
        // 检查是否是常见的菜单结构元素
        const isCommonMenuElement = tagName === 'div' || tagName === 'span' || tagName === 'li' || tagName === 'a';
        
        // 综合判断：更通用的菜单识别逻辑
        if (isCommonMenuElement && (isMenuRole || hasMenuClass)) {
            // 检查可点击样式
            const style = getCachedComputedStyle(element);
            const cursor = style.cursor;
            const pointerEvents = style.pointerEvents;
            const isClickableStyle = cursor === 'pointer' || cursor === 'hand' || pointerEvents !== 'none';
            
            return { type: '菜单项', confidence: 0.8 };
        }
        
        return null; // 不可交互元素或置信度太低
    }
    
    /**
     * 自定义组件库识别（第三层：特定框架组件）
     */
    function detectElementTypeCustom(element, rules) {
        if (!rules || rules.length === 0) return null;
        
        // 按优先级尝试匹配
        for (const rule of rules) {
            try {
                if (rule.matcher && rule.matcher(element)) {
                    const result = rule.extractor ? rule.extractor(element) : null;
                    if (result && result.component_type) {
                        return {
                            type: result.component_type,
                            confidence: result.confidence || 0.8,
                            source: 'custom',
                            metadata: result.metadata || {}
                        };
                    }
                }
            } catch (e) {
                console.warn('组件规则匹配失败:', e);
            }
        }
        return null;
    }
    
    /**
     * 查找关联的label元素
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
        
        // 方式5：查找前面的label元素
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
     * 获取元素文本内容
     */
    function getTextContent(element) {
        if (!element) return null;
        return Array.from(element.childNodes)
            .filter(node => node.nodeType === Node.TEXT_NODE)
            .map(node => node.textContent.trim())
            .join(' ')
            .trim() || null;
    }
    
    /**
     * 提取下拉框选项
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
        
        // 自定义下拉框（需要特殊处理，但这里不实现，由自定义组件库处理）
        return options;
    }
    
    /**
     * 生成XPath
     */
    function getXPathTree(element, stopAtBoundary = true) {
        if (xpathCache.has(element)) return xpathCache.get(element);
        
        const segments = [];
        let currentElement = element;
        
        while (currentElement && currentElement.nodeType === Node.ELEMENT_NODE) {
            // Stop if we hit a shadow root or iframe
            if (
                stopAtBoundary &&
                (currentElement.parentNode instanceof ShadowRoot ||
                  currentElement.parentNode instanceof HTMLIFrameElement)
            ) {
                break;
            }
            
            // Get element position among siblings of the same tag
            let position = 0;
            let sibling = currentElement.previousElementSibling;
            while (sibling) {
                if (sibling.tagName === currentElement.tagName) {
                    position++;
                }
                sibling = sibling.previousElementSibling;
            }
            
            const tagName = currentElement.tagName.toLowerCase();
            const xpathIndex = position > 0 ? `[${position + 1}]` : '';
            segments.unshift(`${tagName}${xpathIndex}`);
            
            currentElement = currentElement.parentNode;
        }
        
        const result = segments.join('/');
        xpathCache.set(element, result);
        return result;
    }
    
    /**
     * 提取元素信息
     */
    function extractElementInfo(element, index, componentLibraryRules) {
        // 第一层：通用规则识别
        const genericResult = detectElementTypeGeneric(element);
        let componentType = null;
        let confidence = 0.0;
        let source = 'generic';
        
        if (genericResult && genericResult.confidence >= 0.8) {
            // 置信度足够高，直接使用
            componentType = genericResult.type;
            confidence = genericResult.confidence;
            source = 'generic';
        } else if (genericResult && genericResult.confidence >= 0.5) {
            // 置信度较低，标记为需要LLM辅助（在Python层处理）
            componentType = genericResult.type;
            confidence = genericResult.confidence;
            source = 'generic_low';
        } else {
            // 通用规则无法识别，尝试自定义组件库（第三层）
            const customResult = detectElementTypeCustom(element, componentLibraryRules || []);
            if (customResult) {
                componentType = customResult.type;
                confidence = customResult.confidence;
                source = 'custom';
            } else {
                // 如果三层都无法识别，返回null
                return null;
            }
        }
        
        // 注入data-test-id（在提取之前）
        const dataTestId = injectDataTestId(element, index);
        
        const tagName = element.tagName.toLowerCase();
        const classList = Array.from(element.classList);
        const attributes = {};
        Array.from(element.attributes).forEach(attr => {
            attributes[attr.name] = attr.value;
        });
        
        const label = findLabel(element);
        const placeholder = element.getAttribute('placeholder') || null;
        const value = element.value || element.textContent || null;
        const options = extractOptions(element);
        
        // 增强语义化信息提取
        const ariaLabel = element.getAttribute('aria-label') || null;
        const ariaLabelledBy = element.getAttribute('aria-labelledby') || null;
        const ariaDescribedBy = element.getAttribute('aria-describedby') || null;
        const title = element.getAttribute('title') || null;
        const alt = element.getAttribute('alt') || null;  // 图片alt属性
        const role = element.getAttribute('role') || null;
        const name = element.getAttribute('name') || null;
        const id = element.getAttribute('id') || null;
        const href = element.getAttribute('href') || (tagName === 'a' ? element.href : null);
        
        // 提取更丰富的文本信息
        const elementInnerText = element.innerText || null;
        const elementTextContent = getTextContent(element) || null;
        
        // 提取父元素和兄弟元素信息（上下文）
        const parent = element.parentElement;
        const parentId = parent?.getAttribute('data-test-id') || null;
        const parentTag = parent?.tagName.toLowerCase() || null;
        const parentClass = parent ? Array.from(parent.classList).join(' ') : null;
        
        // 提取兄弟元素信息（前一个和后一个）
        const prevSibling = element.previousElementSibling;
        const nextSibling = element.nextElementSibling;
        const prevSiblingText = prevSibling ? getTextContent(prevSibling) : null;
        const nextSiblingText = nextSibling ? getTextContent(nextSibling) : null;
        
        // 提取位置信息
        const rect = getCachedBoundingRect(element);
        const isVisible = isElementVisible(element) && isInExpandedViewport(element);
        const isTop = isTopElement(element);
        const position = {
            x: Math.round(rect.left),
            y: Math.round(rect.top),
            width: Math.round(rect.width),
            height: Math.round(rect.height)
        };
        
        // 提取样式信息（用于判断可见性和交互性）
        const style = getCachedComputedStyle(element);
        const computedStyles = {
            display: style.display,
            visibility: style.visibility,
            opacity: style.opacity,
            cursor: style.cursor,
            pointerEvents: style.pointerEvents,
            zIndex: style.zIndex
        };
        
        // 提取元素状态
        const elementIsInteractive = isInteractiveElement(element);
        const elementIsClickable = elementIsInteractive && !element.disabled && element.getAttribute('disabled') !== 'true';
        const elementIsEditable = elementIsInteractive && (element.contentEditable === 'true' || 
            (tagName === 'INPUT' || tagName === 'TEXTAREA') && !element.disabled && !element.readOnly);
        
        // 提取表单相关属性
        const formInfo = {};
        if (tagName === 'input' || tagName === 'select' || tagName === 'textarea') {
            formInfo.formId = element.form?.id || null;
            formInfo.required = element.hasAttribute('required');
            formInfo.autocomplete = element.getAttribute('autocomplete') || null;
            formInfo.pattern = element.getAttribute('pattern') || null;
            formInfo.min = element.getAttribute('min') || null;
            formInfo.max = element.getAttribute('max') || null;
            formInfo.step = element.getAttribute('step') || null;
        }
        
        // 提取链接相关属性
        const linkInfo = {};
        if (tagName === 'a' && href) {
            linkInfo.href = href;
            linkInfo.target = element.getAttribute('target') || null;
            linkInfo.rel = element.getAttribute('rel') || null;
        }
        
        // 提取图片相关属性
        const imageInfo = {};
        if (tagName === 'img') {
            imageInfo.src = element.getAttribute('src') || null;
            imageInfo.alt = alt;
            imageInfo.width = element.width || null;
            imageInfo.height = element.height || null;
        }
        
        return {
            tagName,
            className: classList,
            type: componentType,
            subtype: [],
            // 文本信息
            text: label || ariaLabel || placeholder || title || elementTextContent || null,
            textContent: elementTextContent,
            innerText: elementInnerText,
            // 语义化标签信息
            label: label,
            ariaLabel: ariaLabel,
            ariaLabelledBy: ariaLabelledBy,
            ariaDescribedBy: ariaDescribedBy,
            title: title,
            alt: alt,
            // 属性信息
            placeholder: placeholder,
            value: value,
            name: name,
            id: id,
            role: role,
            href: href,
            readonly: element.hasAttribute('readonly') || element.readOnly,
            // 唯一标识
            dataTestId: dataTestId,
            iframe: false,
            // 状态信息
            state: {
                isVisible,
                isClickable: elementIsClickable,
                isEditable: elementIsEditable,
                isInteractive: elementIsInteractive,
                isTopElement: isTop,
                isRequired: formInfo.required || false,
                isDisabled: element.disabled || element.getAttribute('disabled') === 'true',
                computedStyles: computedStyles,
                position: position
            },
            // 选项信息（下拉框等）
            options,
            // 上下文信息
            context: {
                iframeId: null,
                parentId,
                parentTag: parentTag,
                parentClass: parentClass,
                prevSiblingText: prevSiblingText,
                nextSiblingText: nextSiblingText,
                backendNodeId: index
            },
            // 表单信息
            formInfo: formInfo,
            // 链接信息
            linkInfo: linkInfo,
            // 图片信息
            imageInfo: imageInfo,
            // 定位信息
            xpath: getXPathTree(element),
            attributes: attributes,
            // 识别信息
            confidence: confidence,
            source: source,
            // 元数据
            meta: {
                index,
                timestamp: new Date().toISOString()
            }
        };
    }
    
    /**
     * 应用元素高亮标记
     */
    function applyElementHighlight(element, index, highlightEnabled) {
        if (!highlightEnabled) return;
        
        try {
            const dataTestId = element.getAttribute('data-test-id');
            if (!dataTestId) return;
            
            const tagName = element.tagName.toLowerCase();
            const colors = {
                'button': '#FF6B6B',
                'input': '#4ECDC4',
                'select': '#45B7D1',
                'a': '#96CEB4',
                'textarea': '#FF8C42',
                'default': '#DDA0DD'
            };
            const color = colors[tagName] || colors['default'];
            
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
     */
    function cleanupHighlights() {
        const container = document.getElementById('dom-highlight-container');
        if (container) {
            container.remove();
        }
    }
    
    /**
     * 辅助函数：遍历Shadow DOM
     */
    function traverseShadowDOM(element, callback, selector = '*') {
        // 先处理当前元素 - 确保是Element节点且有matches方法
        if (element.nodeType === 1 && typeof element.matches === 'function') {
            if (element.matches(selector)) {
                callback(element);
            }
        }
        
        // 遍历子元素
        for (let child of element.children) {
            traverseShadowDOM(child, callback, selector);
            
            // 处理Shadow DOM
            if (child.shadowRoot) {
                traverseShadowDOM(child.shadowRoot, callback, selector);
            }
            
            // 处理Web Components（自定义元素）
            if (child.tagName.includes('-')) {
                // 检查是否有Shadow DOM
                if (child.shadowRoot) {
                    traverseShadowDOM(child.shadowRoot, callback, selector);
                } else {
                    // 没有Shadow DOM，直接处理子元素
                    traverseShadowDOM(child, callback, selector);
                }
            }
        }
    }
    
    /**
     * 主提取函数
     */
    function extractDOM(strategy, maxElements, highlightEnabled, componentLibraryRules) {
        // 清理之前的高亮
        cleanupHighlights();
        
        const result = [];
        let index = 0;
        
        // 根据策略选择选择器
        let selector = '*';
        if (strategy === 'interactive') {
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
                '[tabindex]:not([tabindex="-1"])','[onclick]',
                '[contenteditable="true"]',
                // 增强：基于类名的按钮识别（常见模式）
                '*[class*="button"]',
                '*[class*="btn"]',
                '*[class*="submit"]',
                '*[class*="login"]',
                // 增强：菜单相关元素识别
                '*[class*="menu"]',
                '*[class*="nav"]',
                '*[class*="item"]'
            ].join(', ');
        } else if (strategy === 'all_visible') {
            selector = '*';
        }
        
        // 使用Shadow DOM遍历函数获取所有匹配元素
        const elements = [];
        traverseShadowDOM(document, (element) => {
            elements.push(element);
        }, selector);
        
        // 过滤元素：只保留可见、可交互或置信度高的元素
        const filteredElements = elements.filter(element => {
            // 快速检查元素是否可能是交互元素
            if (isInteractiveCandidate(element)) {
                return true;
            }
            
            // 检查元素是否可见
            return isElementVisible(element) && isInExpandedViewport(element);
        });
        
        // 限制元素数量
        const limitedElements = maxElements > 0 ? filteredElements.slice(0, maxElements) : filteredElements;
        
        // 提取元素信息
        for (const element of limitedElements) {
            try {
                const elementInfo = extractElementInfo(element, index, componentLibraryRules);
                if (elementInfo) {
                    result.push(elementInfo);
                    // 应用高亮
                    applyElementHighlight(element, index, highlightEnabled);
                    index++;
                }
            } catch (e) {
                console.warn('提取元素信息失败:', e);
            }
        }
        
        return result;
    }
    
    // 执行提取
    return extractDOM(strategy, maxElements, highlightEnabled, componentLibraryRules);
}
"""


class DOMExtractor:
    """DOM提取器类"""
    
    def __init__(self, page, strategy="interactive", max_elements=1000, highlight_enabled=False):
        """
        初始化DOM提取器
        
        Args:
            page: Playwright Page对象
            strategy: 提取策略，可选值："interactive"（仅交互元素）、"all_visible"（所有可见元素）
            max_elements: 最大提取元素数量
            highlight_enabled: 是否启用元素高亮
        """
        self.page = page
        self.strategy = strategy
        self.max_elements = max_elements
        self.highlight_enabled = highlight_enabled
    
    async def extract_dom(self, component_library_rules=None):
        """
        提取DOM元素信息
        
        Args:
            component_library_rules: 自定义组件库规则
        
        Returns:
            list: 提取的DOM元素信息列表
        """
        # 执行DOM提取脚本
        elements = await self.page.evaluate(
            DOM_EXTRACTION_SCRIPT,
            {
                "strategy": self.strategy,
                "maxElements": self.max_elements,
                "highlightEnabled": self.highlight_enabled,
                "componentLibraryRules": component_library_rules or []
            }
        )
        
        return elements
    
    async def cleanup_highlights(self):
        """
        清理页面上的高亮标记
        """
        await self.page.evaluate("""
            () => {
                const container = document.getElementById('dom-highlight-container');
                if (container) {
                    container.remove();
                }
            }
        """)
