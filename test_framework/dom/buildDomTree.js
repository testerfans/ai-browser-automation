({ highlightElements }) => {
	function detectElementType(element, attributes, classList, tableContext) {

		const tagName = element.tagName.toLowerCase();
		const parentElement = element.parentElement?.tagName.toLowerCase();

		const isCheckbox = element.querySelector('input[type=checkbox]');
		const getComputedStyleOpacity = (el) => window.getComputedStyle(el).opacity;
		const hasTextContent = getOwnText(element);

		switch (tagName) {
			case 'div':
				if (attributes['data-menu-id']) return '一级菜单';
				if (attributes['role'] === 'tab') return 'Tab标签页';
				if (classList.includes('el-submenu__title')) return '一级菜单';
				if (classList.includes('ant-select-selector') && element.querySelector('input[type="search"]') && element.closest('li.ant-pagination-options')) return '每页数据量';
				if (classList.includes('ant-space-item') && !element.querySelector('button') && !element.querySelector('a')) return 'space';  // 暂时没有文本
				if (classList.includes('ant-select-item-option-content')) return '下拉框选项';
				if (classList.includes('ant-table-container')) {
					tableContext.currentTableId = `table-${Math.random().toString(36).slice(2, 10)}`;
					tableContext.columnIndices[tableContext.currentTableId] = 0;
					tableContext.rowIndices[tableContext.currentTableId] = 0;
					return '表格';} 
				break;
			case 'li':
				if (attributes['data-menu-id'] || (attributes['role'] === 'menuitem' && classList.includes('el-menu-item'))) return '二级菜单';
				if (attributes['title'] === '下一页') return '下一页';
				if (attributes['title'] === '上一页') return '上一页';
				if (element.querySelector('button') && attributes['title'] !== '下一页' && attributes['title'] !== '上一页') return '按钮';
				if (attributes['tabindex'] && attributes['title'] !== '下一页' && attributes['title'] !== '上一页') return '分页按钮';
				if (hasTextContent) return '分页总数';
				break;
			case 'span':
				if (classList.includes('ant-breadcrumb-link')) return 'Tab标签页';
				if (classList.includes('ant-picker-clear')) return '日期清空';
				if (parentElement !== 'button' && 
					hasTextContent && 
					!element.closest('li[data-menu-id]') && 
					!element.closest('li[data-submenu-id]') && 
					!element.closest('label[ant-checkbox-wrapper]') && 
					!element.closest('div.ant-select-selector') && 
					!element.closest('a.item') && 
					!element.classList.contains('tit') && 
				    !element.closest('div.items-center'))  return '纯文本';
				if (isCheckbox) {
					const td = element.closest('td');
					const columnIndex = Array.from(element.closest('tr.ant-table-row').children).indexOf(td);
					if (td.querySelector('input[type=checkbox]')) {
						tableContext.columnIndices[tableContext.currentTableId] = columnIndex + 1;
					}
					return '数据项-checkbox';
				}
				break;
			case 'label':
				if (classList.includes('ant-checkbox-wrapper') || classList.includes('ant-radio-button-wrapper')) return '按钮';
				if (classList.includes('ant-radio-wrapper')) return 'radio';
				return '纯文本';
			case 'input':
				if (isDateControl(element)) return '日期控件';
				if (attributes['type'] === 'search' && getComputedStyleOpacity(element) !== '0.5' && getComputedStyleOpacity(element) !== '0') return '下拉框';
				if (attributes['type'] === 'search' && (getComputedStyleOpacity(element) === '0.5' || getComputedStyleOpacity(element) === '0')) return '点击下拉框'; // 只能进行点击
				const td = element.closest('td');
				if (td) {
					const tr = td.closest('tr.ant-table-row');
					if (tr && attributes['type'] !== 'checkbox') {
						const columnIndex = Array.from(tr.children).indexOf(td);
						tableContext.columnIndices[tableContext.currentTableId] = columnIndex + 1;
						return '数据项-输入框';
					}
				}
				if (attributes['type'] === 'text' && element.closest('div.ant-pagination-options-quick-jumper')) return '页面跳转输入框';
				if (attributes['type'] !== 'search' && attributes['type'] !== 'file' && !td) return '输入框';
				break;
			case 'textarea':
				return 'textarea';
			case 'button':
				const prevSibling = element.previousElementSibling;
				if (prevSibling && prevSibling.tagName.toLowerCase() === 'input' && prevSibling.getAttribute('type') === 'file') return '上传';
				if (attributes['aria-label'] === "Close") return '关闭按钮';
				return '按钮';
			case 'a':
				if (classList.includes('toggle-icon')) return 'toggle';
				if (element.closest('td')) {
					const td = element.closest('td');
					const columnIndex = Array.from(element.closest('tr.ant-table-row').children).indexOf(td);
					const firstA = td.querySelector('a');
					if (firstA && element === firstA) {
						tableContext.columnIndices[tableContext.currentTableId] = columnIndex + 1;
					}
					return '数据项-链接';
				}
				if (parentElement !== 'li' && !attributes['disabled'] && attributes['target'] === "_blank" && attributes['href']) return 'popup';
				if (parentElement !== 'li' && !attributes['disabled']) return '链接';
				break;
			case 'th':
				const columnIndex = Array.from(element.parentElement.children).indexOf(element);
				tableContext.columnIndices[tableContext.currentTableId] = columnIndex + 1;
				return '表头';
			case 'td':
				if (!element.querySelector('a') && element.closest('table') && !element.querySelector('input') && (element.closest('tr').getAttribute('aria-hidden') !== 'true' || !element.closest('tr').hasAttribute('aria-hidden'))) {
					const colIndex = Array.from(element.parentElement.children).indexOf(element);
					tableContext.columnIndices[tableContext.currentTableId] = colIndex + 1;
					return '数据项';
				}
				break;
			case 'tr':
				const rowIndex = Array.from(element.parentElement.children).indexOf(element);
				tableContext.rowIndices[tableContext.currentTableId] = rowIndex + 1;
				break;   
			case 'p':
				if (hasTextContent) return '纯文本';
				break; 
		}
		return null;
	}



	function determineElementText(element, type, attributes, textContent) {
		const getLabel = () => {
			let label = element.closest('.ant-form-item')?.querySelector('.ant-form-item-label label');
			if (!label) {
				const spaceItem = element.closest('.ant-space');
				if (spaceItem) {
					label = spaceItem.querySelector('.ant-space-item .ant-form-item-label label');
				}
				if (!label) {
					const colParent = element.closest('.ant-form-item')?.closest('.ant-col');
					if (colParent) {
						const previousSibling = colParent.previousElementSibling;
						if (previousSibling) {
							label = previousSibling.querySelector('.ant-form-item-label label');
						}
					}
				}
			}
			return label;
		};

		const label = getLabel();
		const labelText = label ? getOwnText(label) : '';
		
		switch (type) {
			case '日期控件':
			case '输入框':
			case 'textarea':
				const labelname = labelText === '备注（选填）' ? '备注' : labelText;
				return label ? `${labelname}-${attributes['placeholder'] || ''}`.trim() : attributes['placeholder'] || null;

			case '下拉框':
			case '点击下拉框':
				const selector = element.closest('.ant-select-selector');
				const placeholder = getOwnText(selector?.querySelector('.ant-select-selection-placeholder'));
				return placeholder ? `${labelText}-${placeholder}`.trim() : labelText || null;

			case 'space':
				const tooltip = element.querySelector('.ant-tooltip-inner');
				return getOwnText(tooltip) || null;

			case '日期清空':
				return `${labelText}-日期清空`;

			case 'radio':
				const requiredLabel = element.closest('.ant-form-item')?.querySelector('.ant-form-item-required');
				const requiredLabelText = getOwnText(requiredLabel);
				return requiredLabelText ? `${requiredLabelText}-${getDeepText(element)}`.trim() : getDeepText(element).trim();

			case '上一页':
			case '下一页':
			case '每页数据量':
				return type;
			
			case '关闭按钮':
				return '关闭';

			case '二级菜单':
				return (getOwnText(element) || textContent).replace(/\b\d+\d*\b/g, '').trim();

			case '按钮':
				const buttonText = getDeepText(element);
				return buttonText === '关闭' ? '取消' : buttonText;

			case '页面跳转输入框':
				return '页面跳转';

			case '数据项-链接':
			case '数据项-输入框':
				const tagName = element.tagName.toLowerCase();
				if (tagName === 'input') {
					return getOwnText(element) || element.getAttribute('placeholder') || element.value || '';
				} else if (tagName === 'a') {
					return getOwnText(element) || '';
				}
				break;

			case '数据项-checkbox':
				return 'checkbox';

			case '表头':
				return `表头-${element.querySelector('input[type=checkbox]') ? 'checkbox' : getOwnText(element) || textContent || null}`;

			case 'Tab标签页':
				return `Tab-${getOwnText(element) || textContent || null}`;

			case '分页按钮':
				let text = getOwnText(element) || textContent || null;
				text = text === '•••' ? attributes['title'] : `第${text}页`;
				return text;

			case '一级菜单':
			case '纯文本':
			case '链接':
			case '数据项':
			case 'popup':
			case 'toggle':
			case '下拉框选项':
				return getOwnText(element) || textContent || null;
		}
	}

	function determineElementValue(element, type) {
		switch (type) {
			case '下拉框':
				// Find the nearest parent 'span' element
				var parentSpan = element.closest('span');
				// Get the value from the next sibling 'span' element
				var nextSiblingSpan = parentSpan ? parentSpan.nextElementSibling : null;
				if (nextSiblingSpan) {
					return nextSiblingSpan.value || nextSiblingSpan.textContent;
				}
				break;
		}
		return element.value || element.textContent;
	}

	const COLOR_POOL = [
		'red', 'blue', 'green', 'purple', 'orange',
		'pink', 'cyan', 'yellow', 'teal', 'brown'
	];
	
	const DATE_KEYWORDS = ['日期', '时间', '开始', '结束', '年', '月', '日'];
		

	function getOwnText(element) {
		/** Extracts direct text content from an element’s text nodes */
		if (!element) return '';
		return Array.from(element.childNodes ?? [])
			.filter(node => node.nodeType === Node.TEXT_NODE)
			.map(node => node.textContent.trim())
			.join(' ')
			.trim();
	}

	function getDeepText(element, depth = 0, maxDepth = 4) {
		/** Recursively extracts text content up to a max depth, excluding <i> tags */
		if (!element || depth >= maxDepth) return '';
		return Array.from(element.childNodes)
			.filter(node => node.nodeType === Node.TEXT_NODE ||
							(node.nodeType === Node.ELEMENT_NODE && node.tagName.toLowerCase() !== 'i'))
			.map(node => node.nodeType === Node.TEXT_NODE
				? node.textContent.trim()
				: getDeepText(node, depth + 1))
			.join(' ')
			.trim();
	}


	function getAttributes(element) {
		/** Converts an element’s attributes to a key-value object */
		if (!element?.attributes) return {};
		return Object.fromEntries(
			Array.from(element.attributes).map(attr => [attr.name, attr.value])
		);
	}


	function isOnTheVisible(element) {
		const rect = element.getBoundingClientRect();
		return rect.width > 0 && rect.height > 0;
	}
		
	function isCovered(element) {
		const rect = element.getBoundingClientRect();
		const centerX = rect.left + rect.width / 2;
		const centerY = rect.top + rect.height / 2;
		const topElement = document.elementFromPoint(centerX, centerY);

		// 如果 `topElement` 是 <td>，并且 `element` 在 `td` 内，则认为是可见的
		if (topElement && topElement.tagName === "TD" && topElement.contains(element)) {
			return false; // 不被覆盖（可见）
		}

		return topElement && !element.contains(topElement);
	}
		
		
		
	function isElementEditable(element) {
			/** Determines if an element is editable */
			if (!element || window.getComputedStyle(element).opacity === '0') return false;
			if (element.contentEditable === 'true') return true;
			return (element.tagName === 'INPUT' || element.tagName === 'TEXTAREA') && !element.disabled && !element.readOnly;
	}
	

	
	function isElementClickable(element, type) {
		if (element.disabled || element.getAttribute('disabled') === 'true') {
			return false;
		}

		// Check if any child element is disabled
		const hasDisabledChild = Array.from(element.querySelectorAll('*')).some(child => child.disabled || child.getAttribute('disabled') === 'true');
		if (hasDisabledChild) {
			return false;
		}

		const clickableTypes = [
			'一级菜单', '二级菜单', '下拉框', '点击下拉框', '下拉框选项', '每页数据量', '上一页', '下一页', 'Tab标签页', 'space',
			'分页按钮', '按钮', '上传', '关闭按钮', '链接', 'popup', '数据项-输入框', '数据项-checkbox', 'radio', 'toggle', 
			'日期清空', '日期控件', '页面跳转输入框', '输入框', 'textarea'
		];

		if (type === '纯文本') {
			return false;
		}

		return clickableTypes.includes(type);
	}


	function isNavigatable(element) {
		/** Checks if an element is a clickable link */
		const href = element.getAttribute('href');
		const style = window.getComputedStyle(element);
		return href && href !== '#' && style.pointerEvents !== 'none' && style.display !== 'none' && style.visibility !== 'hidden';
	}
	
	
	function determineElementState(element, type) {
		const isVisible = isOnTheVisible(element) && !isCovered(element);
		
		if (!isVisible) {
			return {
				isVisible: false,
				isClickable: false,
				isEditable: false,
				isNavigatable: false
			};
		}
		
		const isClickable = isElementClickable(element, type);
		const isEditable = isElementEditable(element);
		// const isNavigatable = isNavigatable(element);

		return {
			isVisible,
			isClickable,
			isEditable,
			isNavigatable: 'none'
		};
	}



	function isDateControl(element) {
		/** Identifies if an element is a date picker */
		const placeholder = element.getAttribute('placeholder') || '';
		const inputType = element.getAttribute('type') || '';
		const parentDiv = element.parentElement;
		return ['date', 'datetime', 'datetime-local'].includes(inputType) ||
			   (DATE_KEYWORDS.some(k => placeholder.includes(k)) &&
				(parentDiv?.classList.contains('ant-picker-input') || parentDiv?.querySelector('svg')));
	}


	function applyTestIdAndHighlight(element, index, shouldHighlight) {
			/** Applies a unique data-test-id and optional highlight to an element */
		const dataTestId = `test-${Math.random().toString(36).slice(2, 10)}`;
		try {
			element.setAttribute('data-test-id', dataTestId);
			if (shouldHighlight) {
				const currentOpacity = window.getComputedStyle(element).opacity;
				if (currentOpacity === '0') {
					element.style.opacity = '0.5';  // Make sure it's visible
				}
				element.style.outline = `2px solid ${COLOR_POOL[index % COLOR_POOL.length]}`;
				// element.style.display = 'block'; // 确保显示
				element.style.minHeight = '1px'; // 防止塌陷
				element.parentElement.style.overflow = 'visible'; // 避免裁剪
			}
		} catch (error) {
			console.warn(`Failed to apply data-test-id or highlight to ${element.tagName.toLowerCase()}: ${error.message}`);
		}
		return dataTestId;
	}


	function getSubtypeAndType(type) {
		const subtype = [];

		if (['数据项-链接', '数据项-输入框', '数据项-checkbox'].includes(type)) {
			if (type === '数据项-输入框') {
				subtype.push('输入框');
				type = '数据项';
			} else if (type === '数据项-链接') {
				subtype.push('链接');
				type = '数据项';
			} else if (type === '数据项-checkbox') {
				subtype.push('checkbox');
				type = '数据项';
			} else {
				subtype.push('');
			}
		}

		if (type === '页面跳转输入框') {
			type = '输入框';
			subtype.push('页面跳转');
		}

		return { type, subtype };
	}


	function getParentIdForMenuItem(element, indexRef, result) {
		let parentId = null;
		const parentDiv = element.closest('ul')?.previousElementSibling;
		if (parentDiv?.tagName.toLowerCase() === 'div') {
			const parentDataTestId = parentDiv.getAttribute('data-test-id') || `auto-parent-${indexRef[0]}`;
			parentId = result.find(item => item.dataTestId === parentDataTestId)?.meta.index || parentDataTestId;
			if (!parentDiv.getAttribute('data-test-id')) {
				parentDiv.setAttribute('data-test-id', parentDataTestId);
			}
		}
		return parentId;
	}


	function getColumnAndRowIndices(element, type, tableContext) {
		let columnIndex = null;
		let rowIndex = null;

		// Check if the element is inside a table
		const isInTable = !!element.closest('table');

		if (isInTable && ['表头', '数据项', '数据项-链接', '数据项-输入框', '数据项-checkbox'].includes(type) && tableContext.currentTableId) {
			columnIndex = tableContext.columnIndices[tableContext.currentTableId];
			rowIndex = tableContext.rowIndices[tableContext.currentTableId] - 1;
		}

		return { columnIndex, rowIndex };
	}
	
	function getNumberOfPage(root, type) {
		switch (type) {

			case '数据项-链接':
			case '数据项-输入框':
			case '数据项-checkbox':
			case '数据项':
				const pageElement = root.querySelector('li.ant-pagination-item-active');
				if (pageElement) {
					return getDeepText(pageElement);
				}
				break;
		}

	}
	

	function traverseElements(root, result, indexRef, shouldHighlight) {
		/** Traverses DOM elements and builds a structured result array */
		const tableContext = { columnIndices: {}, rowIndices: {}, currentTableId: null };
		const elements = root.getElementsByTagName('*');

		for (const element of elements) {
		
			const tagName = element.tagName.toLowerCase();
			const classList = Array.from(element.classList);
			const attributes = getAttributes(element);
			let type = detectElementType(element, attributes, classList, tableContext);
			if (!type) continue;
			
			const textContent = getDeepText(element) || null;
			let text = determineElementText(element, type, attributes, textContent);
			if (!text && type !== '表格') continue;
			
			const state = determineElementState(element, type);
			const value = determineElementValue(element, type);
			const numberOfPage = getNumberOfPage(root, type);
			
			const inIframe = !!element.ownerDocument.defaultView.frameElement;
			const iframeId = inIframe ? element.ownerDocument.defaultView.frameElement.id : null;
			const dataTestId = applyTestIdAndHighlight(element, indexRef[0], shouldHighlight);
			
			let parentId = element.parentElement?.getAttribute('data-test-id') || null;
			if (tagName === 'li' && attributes['role'] === 'menuitem') {
				parentId = getParentIdForMenuItem(element, indexRef, result);
			}
			
			const { type: newType, subtype } = getSubtypeAndType(type);
			const { columnIndex, rowIndex } = getColumnAndRowIndices(element, newType, tableContext);
			
			result.push({
				tagName,
				className: classList,
				type: newType,
				subtype,
				text, // 定位文本
				textContent: text ? null : textContent, // 后期可以取消
				value: value, // 实际值,待补充
				readonly: element.hasAttribute('readonly'),
				dataTestId,
				iframe: inIframe,
				state: state,
				numberOfPage: numberOfPage,
				context: {
					iframeId,
					parentId,
					...(tableContext.currentTableId ? { tableId: tableContext.currentTableId } : {}),
					...(columnIndex !== null ? { columnIndex } : {}),
					...(rowIndex !== null ? { rowIndex } : {})
				},
				meta: {
					index: indexRef[0]++,
					timestamp: new Date().toISOString()
				}
			});

			if (element.shadowRoot) {
				traverseElements(element.shadowRoot, result, indexRef, shouldHighlight);
			}
		}
		const iframes = root.getElementsByTagName('iframe');
			for (const iframe of iframes) {
				try {
					if (iframe.contentDocument) {
						traverseElements(iframe.contentDocument, result, indexRef, shouldHighlight);
					}
				} catch (error) {
					console.warn(`Cannot access iframe content: ${error.message}`);
				}
			}
	}

	document.querySelectorAll('[data-test-id]').forEach(elem => elem.removeAttribute('data-test-id'));
	const result = [];
	const indexRef = [0];
	traverseElements(document, result, indexRef, highlightElements);
	return result;


}