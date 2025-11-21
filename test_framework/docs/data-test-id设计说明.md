# data-test-id 设计说明

**日期**: 2025-11-21  
**版本**: v3.0  
**说明**: data-test-id注入机制的设计说明

---

## 一、核心设计原则

### 1.1 注入时机

**关键要求**：**在DOM提取之前注入**

```
流程顺序：
1. 注入data-test-id（基于稳定特征生成确定性ID）
2. 提取DOM元素信息（此时data-test-id已存在）
3. 应用高亮标记（如果启用）
```

**原因**：
- DOM提取时需要获取data-test-id信息
- 确保提取的元素信息中包含data-test-id
- 支持后续的定位和缓存机制

### 1.2 一致性保证

**关键要求**：**DOM无变化时，多次提取生成相同的ID**

**设计目标**：
- 第一次执行：生成ID `test-a1b2c3d4`
- 第二次执行（DOM无变化）：生成相同的ID `test-a1b2c3d4`
- 支持缓存：可以缓存ID与元素的映射关系
- 支持直接使用：如果元素已存在data-test-id且验证有效，直接使用

---

## 二、生成算法

### 2.1 确定性ID生成

**算法流程**：

```javascript
function generateDeterministicId(element, index) {
    // 1. 收集稳定特征
    const features = {
        tag: element.tagName.toLowerCase(),
        id: element.id || '',
        classes: Array.from(element.classList).sort().slice(0, 3).join(','),
        attributes: [
            element.getAttribute('id'),
            element.getAttribute('name'),
            element.getAttribute('type'),
            element.getAttribute('role')
        ].filter(Boolean).join(','),
        position: getElementPosition(element),
        text: (element.textContent || '').trim().substring(0, 20)
    };
    
    // 2. 生成特征字符串
    const featureString = JSON.stringify(features);
    
    // 3. 计算哈希值
    const hash = simpleHash(featureString);
    
    // 4. 返回格式化的ID
    return `test-${hash}`;
}
```

### 2.2 稳定特征收集

**特征列表**：

1. **标签名**（tag）
   - 元素的HTML标签名（如：input、button、select）
   - 最稳定的特征之一

2. **ID属性**（id）
   - 元素的id属性（如果存在）
   - 非常稳定的特征

3. **类名**（classes）
   - 排序后取前3个类名
   - 确保顺序一致性

4. **关键属性**（attributes）
   - id、name、type、role等关键属性
   - 过滤空值，确保一致性

5. **相对位置**（position）
   - 基于父元素和兄弟元素的位置信息
   - 格式：`{parentTag}:{parentClasses}:{index}`

6. **文本内容**（text）
   - 元素文本内容的前20个字符
   - 用于区分相同结构但不同内容的元素

### 2.3 哈希算法

**简单哈希算法**：

```javascript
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
```

**特点**：
- 确定性：相同输入产生相同输出
- 快速：简单的位运算
- 一致性：确保多次执行结果一致

---

## 三、验证机制

### 3.1 ID验证

**验证流程**：

```javascript
function validateDataTestId(element, existingId) {
    // 1. 提取ID中的哈希值
    const hashMatch = existingId.match(/^test-([a-f0-9]+)$/);
    if (!hashMatch) return false;
    
    // 2. 重新计算当前元素的ID
    const currentId = generateDeterministicId(element, 0);
    
    // 3. 比较是否一致
    return currentId === existingId;
}
```

**使用场景**：
- 元素已存在data-test-id时，验证是否仍然有效
- 如果验证通过，直接使用现有ID，保持一致性
- 如果验证失败，重新生成ID

---

## 四、缓存支持

### 4.1 缓存机制

**设计目标**：
- 相同元素在多次提取时ID一致
- 可以缓存ID与元素的映射关系
- 提高后续提取的性能

**缓存策略**：

```python
class DOMCache:
    """DOM缓存"""
    
    def __init__(self):
        self.element_cache = {}  # 元素特征 -> data-test-id映射
        self.id_cache = {}  # data-test-id -> 元素信息映射
    
    def get_or_generate_id(self, element_features: str) -> str:
        """获取或生成ID"""
        if element_features in self.element_cache:
            return self.element_cache[element_features]
        
        # 生成新ID
        new_id = generate_deterministic_id(element_features)
        self.element_cache[element_features] = new_id
        return new_id
```

### 4.2 缓存失效

**失效条件**：
- DOM结构发生变化
- 元素特征发生变化
- 页面导航或刷新

**处理方式**：
- 每次提取时验证现有ID是否有效
- 如果无效，清除缓存并重新生成

---

## 五、实施流程

### 5.1 DOM提取流程

```
1. 选择元素（根据策略选择器）
   ↓
2. 注入data-test-id（基于稳定特征生成）
   - 检查是否已存在ID
   - 如果存在且有效，直接使用
   - 如果不存在或无效，重新生成
   ↓
3. 提取元素信息（包含data-test-id）
   - 提取所有元素属性
   - 包含data-test-id信息
   ↓
4. 应用高亮标记（如果启用）
   ↓
5. 构建DOMState对象
```

### 5.2 代码实现

```javascript
function extractDOM(strategy, highlightEnabled) {
    // 第一步：先为所有元素注入data-test-id（在提取之前）
    const elementIdMap = new Map();
    for (const element of elements) {
        // 跳过不可见元素
        if (!isVisible(element)) continue;
        
        // 注入data-test-id（确定性生成）
        const dataTestId = injectDataTestId(element, index);
        elementIdMap.set(element, dataTestId);
        index++;
    }
    
    // 第二步：提取元素信息（此时data-test-id已存在）
    index = 0;
    for (const element of elements) {
        if (!isVisible(element)) continue;
        
        const info = extractElementInfo(element, index);
        if (info) {
            // data-test-id已在第一步注入，这里直接提取
            result.push(info);
            index++;
        }
    }
    
    return result;
}
```

---

## 六、优势总结

### 6.1 一致性保证

- ✅ **确定性生成**：基于稳定特征，确保相同元素生成相同ID
- ✅ **支持缓存**：可以缓存ID映射关系，提高性能
- ✅ **支持直接使用**：如果元素已存在ID且有效，直接使用

### 6.2 性能优化

- ✅ **减少重复计算**：相同元素不需要重复生成ID
- ✅ **缓存支持**：可以缓存ID映射，提高后续提取速度
- ✅ **验证机制**：快速验证现有ID是否有效

### 6.3 定位稳定性

- ✅ **最高优先级**：data-test-id是定位器的最高优先级
- ✅ **稳定性高**：不依赖可能变化的CSS选择器
- ✅ **准确性高**：唯一标识，避免误匹配

---

## 七、注意事项

### 7.1 特征稳定性

**关键点**：
- 使用的特征必须是稳定的（不会频繁变化）
- 避免使用动态内容（如时间戳、随机数等）
- 确保特征收集的一致性（排序、过滤等）

### 7.2 哈希冲突

**处理方式**：
- 使用8位十六进制哈希值（足够大，冲突概率低）
- 如果发生冲突，可以通过增加特征维度解决
- 实际使用中冲突概率极低

### 7.3 DOM变化检测

**处理方式**：
- 每次提取时验证现有ID是否有效
- 如果元素特征发生变化，重新生成ID
- 支持增量更新，只处理变化的元素

---

**最后更新**：2025-11-21

