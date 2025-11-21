"""
DOM提取器

基于浏览器原生API的通用DOM提取脚本
实现三层漏斗策略：通用规则 → LLM辅助 → 自定义组件库
"""

# DOM提取的JavaScript脚本（三层漏斗策略）
DOM_EXTRACTION_SCRIPT = """
(strategy, maxElements, highlightEnabled, componentLibraryRules) => {
    /**
     * 生成确定性ID（基于元素稳定特征）
     */
    function generateDeterministicId(element, index) {
        // 收集稳定特征
        const tagName = element.tagName.toLowerCase();
        const elementId = element.id || '';
        const classList = Array.from(element.classList).sort().slice(0, 3);
        const keyAttributes = {};
        ['id', 'name', 'type', 'role'].forEach(key => {
            const value = element.getAttribute(key);
            if (value) keyAttributes[key] = value;
        });
        const position = getElementPosition(element);
        const text = (element.textContent || '').trim().substring(0, 20);
        
        // 生成特征字符串
        const features = {
            tag: tagName,
            id: elementId,
            classes: classList.join(','),
            attributes: Object.keys(keyAttributes).sort().map(k => `${k}=${keyAttributes[k]}`).join(','),
            position: position,
            text: text
        };
        const featureString = JSON.stringify(features);
        
        // 计算哈希值（简单哈希算法，确保一致性）
        let hash = 0;
        for (let i = 0; i < featureString.length; i++) {
            const char = featureString.charCodeAt(i);
            hash = ((hash << 5) - hash) + char;
            hash = hash & hash; // Convert to 32bit integer
        }
        const hashHex = Math.abs(hash).toString(16).substring(0, 8).padStart(8, '0');
        
        return `test-${hashHex}`;
    }
    
    /**
     * 获取元素的相对位置（用于生成确定性ID）
     */
    function getElementPosition(element) {
        const parent = element.parentElement;
        if (!parent) return 'root';
        
        const siblings = Array.from(parent.children);
        const index = siblings.indexOf(element);
        const parentTag = parent.tagName.toLowerCase();
        const parentClasses = Array.from(parent.classList).sort().slice(0, 2).join(',');
        
        return `${parentTag}:${parentClasses}:${index}`;
    }
    
    /**
     * 验证data-test-id是否仍然有效
     */
    function validateDataTestId(element, existingId) {
        const hashMatch = existingId.match(/^test-([a-f0-9]+)$/);
        if (!hashMatch) return false;
        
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
     * 通用组件类型识别（第一层：通用规则）
     */
    function detectElementTypeGeneric(element) {
        const tagName = element.tagName.toLowerCase();
        const role = element.getAttribute('role');
        const type = element.getAttribute('type');
        const contentEditable = element.contentEditable === 'true';
        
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
        const className = element.className || '';
        const classList = Array.from(element.classList || []);
        const hasButtonClass = classList.some(cls => 
            cls.toLowerCase().includes('button') || 
            cls.toLowerCase().includes('btn') ||
            cls.toLowerCase().includes('submit') ||
            cls.toLowerCase().includes('login')
        );
        const hasDisableClass = classList.some(cls => 
            cls.toLowerCase().includes('disable') || 
            cls.toLowerCase().includes('disabled')
        );
        
        // 如果包含button相关类名且不包含disable，很可能是按钮
        if (hasButtonClass && !hasDisableClass && (tagName === 'div' || tagName === 'span')) {
            // 检查CSS样式（cursor: pointer）
            const style = window.getComputedStyle(element);
            const cursor = style.cursor;
            const pointerEvents = style.pointerEvents;
            
            // 如果cursor是pointer且pointer-events不是none，很可能是可点击按钮
            if (cursor === 'pointer' && pointerEvents !== 'none') {
                return { type: '按钮', confidence: 0.75 };
            }
            
            // 即使没有cursor:pointer，如果类名明确包含button/login，也认为是按钮
            if (classList.some(cls => 
                cls.toLowerCase() === 'button' || 
                cls.toLowerCase() === 'login-button' ||
                cls.toLowerCase().includes('login') && cls.toLowerCase().includes('button')
            )) {
                return { type: '按钮', confidence: 0.7 };
            }
            
            // 其他情况，置信度较低
            return { type: '按钮', confidence: 0.6 };
        }
        
        // 6. 基于类名识别菜单项（增强）
        const hasMenuClass = classList.some(cls => {
            const clsLower = cls.toLowerCase();
            return clsLower.includes('menu') || 
                   clsLower.includes('nav') || 
                   (clsLower.includes('item') && (tagName === 'span' || tagName === 'div' || tagName === 'li'));
        });
        
        if (hasMenuClass && (tagName === 'span' || tagName === 'div' || tagName === 'li' || tagName === 'a')) {
            // 检查是否可点击（通过计算样式）
            const style = window.getComputedStyle(element);
            const cursor = style.cursor;
            const pointerEvents = style.pointerEvents;
            
            // 如果cursor是pointer或pointerEvents不是none，很可能是菜单项
            if (cursor === 'pointer' || (pointerEvents !== 'none' && pointerEvents !== '')) {
                // 检查父元素是否也是菜单容器
                const parent = element.parentElement;
                if (parent) {
                    const parentClasses = Array.from(parent.classList || []).map(cls => cls.toLowerCase());
                    const hasMenuParent = parentClasses.some(cls => 
                        cls.includes('menu') || cls.includes('nav') || cls.includes('item')
                    );
                    if (hasMenuParent) {
                        return { type: '菜单项', confidence: 0.8 };
                    }
                }
                // 即使没有菜单父元素，如果cursor是pointer，也可能是菜单项
                if (cursor === 'pointer') {
                    return { type: '菜单项', confidence: 0.7 };
                }
            }
        }
        
        // 7. 基于文本内容和样式的按钮识别
        const textContent = (element.textContent || '').trim().toLowerCase();
        const buttonKeywords = ['登录', '提交', '确认', '保存', '取消', '确定', 'login', 'submit', 'confirm', 'save', 'cancel', 'ok'];
        const hasButtonText = buttonKeywords.some(keyword => textContent.includes(keyword.toLowerCase()));
        
        if (hasButtonText && (tagName === 'div' || tagName === 'span')) {
            const style = window.getComputedStyle(element);
            const cursor = style.cursor;
            const pointerEvents = style.pointerEvents;
            
            // 如果文本是按钮关键词且cursor是pointer，很可能是按钮
            if (cursor === 'pointer' && pointerEvents !== 'none') {
                return { type: '按钮', confidence: 0.65 };
            }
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
        
        // 检查是否有disable相关的类名
        const classList = Array.from(element.classList || []);
        const hasDisableClass = classList.some(cls => 
            cls.toLowerCase().includes('disable') || 
            cls.toLowerCase().includes('disabled')
        );
        if (hasDisableClass) {
            return false;
        }
        
        // 检查CSS样式
        const style = window.getComputedStyle(element);
        if (style.pointerEvents === 'none' || style.display === 'none' || style.visibility === 'hidden') {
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
     * 提取元素信息
     */
    function extractElementInfo(element, index) {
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
        const innerText = element.innerText || null;
        const textContent = getTextContent(element) || null;
        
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
        const rect = element.getBoundingClientRect();
        const isVisible = rect.width > 0 && rect.height > 0;
        const position = {
            x: Math.round(rect.left),
            y: Math.round(rect.top),
            width: Math.round(rect.width),
            height: Math.round(rect.height)
        };
        
        // 提取样式信息（用于判断可见性和交互性）
        const style = window.getComputedStyle(element);
        const computedStyles = {
            display: style.display,
            visibility: style.visibility,
            opacity: style.opacity,
            cursor: style.cursor,
            pointerEvents: style.pointerEvents,
            zIndex: style.zIndex
        };
        
        const elementIsClickable = isClickable(element, componentType);
        const elementIsEditable = isEditable(element);
        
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
            // 文本信息（多种来源）
            text: label || ariaLabel || placeholder || title || textContent || null,
            textContent: textContent,
            innerText: innerText,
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
                isNavigatable: tagName === 'a' && href ? true : false,
                isRequired: formInfo.required || false,
                isDisabled: element.disabled || element.getAttribute('disabled') === 'true',
                computedStyles: computedStyles,
                position: position
            },
            // 选项信息（下拉框等）
            options,
            // 上下文信息（增强）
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
            xpath: getXPath(element),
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
     * 主提取函数
     */
    function extractDOM(strategy, maxElements, highlightEnabled) {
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
                '[tabindex]:not([tabindex="-1"])',
                '[onclick]',
                '[contenteditable="true"]',
                // 增强：基于类名的按钮识别（常见模式）
                '*[class*="button"]:not([class*="disable"]):not([disabled])',
                '*[class*="btn"]:not([class*="disable"]):not([disabled])',
                '*[class*="submit"]:not([class*="disable"]):not([disabled])',
                '*[class*="login"]:not([class*="disable"]):not([disabled])',
                // 增强：菜单相关元素识别
                '*[class*="menu"]:not([class*="disable"]):not([disabled])',
                '*[class*="nav"]:not([class*="disable"]):not([disabled])',
                '*[class*="item"]:not([class*="disable"]):not([disabled])',
                // 增强：基于样式的可点击元素识别
                '*[style*="cursor: pointer"]',
                '*[style*="cursor:pointer"]'
            ].join(', ');
        } else if (strategy === 'all_visible') {
            selector = '*';
        }
        
        const elements = document.querySelectorAll(selector);
        
        // 第一步：先为所有元素注入data-test-id（在提取之前）
        const elementIdMap = new Map();
        for (const element of elements) {
            const rect = element.getBoundingClientRect();
            if (rect.width === 0 || rect.height === 0) continue;
            if (rect.top > window.innerHeight + 2000) continue;
            
            const dataTestId = injectDataTestId(element, index);
            elementIdMap.set(element, dataTestId);
            index++;
        }
        
        // 第二步：提取元素信息（此时data-test-id已存在）
        index = 0;
        for (const element of elements) {
            const rect = element.getBoundingClientRect();
            if (rect.width === 0 || rect.height === 0) continue;
            if (rect.top > window.innerHeight + 2000) continue;
            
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
    
    return extractDOM(strategy, maxElements, highlightEnabled);
}
"""

