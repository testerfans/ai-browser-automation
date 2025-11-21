"""
相似度匹配器
计算用例之间的相似度，用于用例检索
"""

import logging
from typing import List

from test_framework.models.test_case import NaturalLanguageCase

logger = logging.getLogger(__name__)


class SimilarityMatcher:
    """相似度匹配器"""
    
    def calculate_similarity(
        self,
        case1: NaturalLanguageCase,
        case2: NaturalLanguageCase
    ) -> float:
        """
        计算两个用例的相似度
        
        Args:
            case1: 用例1
            case2: 用例2
            
        Returns:
            相似度 (0-1)
        """
        # 名称相似度（使用编辑距离）
        name_similarity = self._text_similarity_advanced(case1.name, case2.name)
        
        # 步骤相似度（使用编辑距离和文本相似度）
        steps_similarity = self._steps_similarity_advanced(case1.steps, case2.steps)
        
        # 描述相似度
        desc_similarity = self._text_similarity_advanced(
            case1.description or "", 
            case2.description or ""
        )
        
        # 综合相似度（加权平均）
        similarity = name_similarity * 0.3 + steps_similarity * 0.6 + desc_similarity * 0.1
        
        return similarity
    
    def _text_similarity(self, text1: str, text2: str) -> float:
        """计算文本相似度（简单实现，保留用于兼容）"""
        return self._text_similarity_advanced(text1, text2)
    
    def _text_similarity_advanced(self, text1: str, text2: str) -> float:
        """计算文本相似度（使用编辑距离）"""
        if not text1 and not text2:
            return 1.0
        if not text1 or not text2:
            return 0.0
        
        if text1 == text2:
            return 1.0
        
        # 包含关系
        text1_lower = text1.lower()
        text2_lower = text2.lower()
        if text1_lower in text2_lower or text2_lower in text1_lower:
            return 0.9
        
        # 编辑距离相似度
        edit_distance = self._levenshtein_distance(text1_lower, text2_lower)
        max_len = max(len(text1_lower), len(text2_lower))
        if max_len == 0:
            return 0.0
        
        edit_similarity = 1.0 - (edit_distance / max_len)
        
        # Jaccard 相似度（基于字符集合）
        set1 = set(text1_lower)
        set2 = set(text2_lower)
        intersection = len(set1 & set2)
        union = len(set1 | set2)
        jaccard_similarity = intersection / union if union > 0 else 0.0
        
        # 综合相似度
        similarity = (edit_similarity * 0.6 + jaccard_similarity * 0.4)
        return similarity
    
    def _levenshtein_distance(self, s1: str, s2: str) -> int:
        """计算编辑距离（Levenshtein距离）"""
        if len(s1) < len(s2):
            return self._levenshtein_distance(s2, s1)
        
        if len(s2) == 0:
            return len(s1)
        
        previous_row = range(len(s2) + 1)
        for i, c1 in enumerate(s1):
            current_row = [i + 1]
            for j, c2 in enumerate(s2):
                insertions = previous_row[j + 1] + 1
                deletions = current_row[j] + 1
                substitutions = previous_row[j] + (c1 != c2)
                current_row.append(min(insertions, deletions, substitutions))
            previous_row = current_row
        
        return previous_row[-1]
    
    def _steps_similarity_advanced(self, steps1: List[str], steps2: List[str]) -> float:
        """计算步骤相似度（使用编辑距离和文本相似度）"""
        if not steps1 and not steps2:
            return 1.0
        if not steps1 or not steps2:
            return 0.0
        
        # 如果步骤数量相同，逐项比较
        if len(steps1) == len(steps2):
            similarities = [
                self._text_similarity_advanced(s1, s2) 
                for s1, s2 in zip(steps1, steps2)
            ]
            return sum(similarities) / len(similarities) if similarities else 0.0
        
        # 如果步骤数量不同，使用最长公共子序列的思想
        # 简化实现：计算所有步骤对的平均相似度
        all_similarities = []
        for s1 in steps1:
            max_sim = max(
                [self._text_similarity_advanced(s1, s2) for s2 in steps2],
                default=0.0
            )
            all_similarities.append(max_sim)
        
        return sum(all_similarities) / len(all_similarities) if all_similarities else 0.0
    
    def _steps_similarity(self, steps1: List[str], steps2: List[str]) -> float:
        """计算步骤相似度"""
        if not steps1 or not steps2:
            return 0.0
        
        # 简单的步骤匹配
        matched = 0
        for step1 in steps1:
            for step2 in steps2:
                if self._text_similarity(step1, step2) > 0.7:
                    matched += 1
                    break
        
        return matched / max(len(steps1), len(steps2))

