"""
用例存储系统
保存用例转换关系，支持相似用例检索和自学习
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any

from test_framework.models.test_case import (
    NaturalLanguageCase,
    StructuredTestCase,
    PreciseTestCase,
    PreciseStep,
)
from test_framework.storage.similarity_matcher import SimilarityMatcher

logger = logging.getLogger(__name__)


class TestCaseStorage:
    """用例存储与检索系统"""
    
    def __init__(self, storage_path: str | Path = "test_framework_storage"):
        """
        初始化用例存储
        
        Args:
            storage_path: 存储路径
        """
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self.similarity_matcher = SimilarityMatcher()
        
        # 内存缓存
        self._cases_cache: Dict[str, Dict[str, Any]] = {}
        self._load_cases()
    
    def _load_cases(self):
        """加载已保存的用例"""
        cases_file = self.storage_path / "cases.json"
        if cases_file.exists():
            try:
                with open(cases_file, 'r', encoding='utf-8') as f:
                    self._cases_cache = json.load(f)
                logger.info(f"加载了 {len(self._cases_cache)} 个已保存的用例")
            except Exception as e:
                logger.error(f"加载用例失败: {e}")
                self._cases_cache = {}
    
    def _build_index(self):
        """构建用例索引（用于快速查找）"""
        self._cases_index = {}
        for case_id, case_record in self._cases_cache.items():
            natural_data = case_record.get("natural_language", {})
            case_name = natural_data.get("name", "")
            if case_name:
                if case_name not in self._cases_index:
                    self._cases_index[case_name] = []
                self._cases_index[case_name].append(case_id)
    
    def _save_cases(self):
        """保存用例到文件"""
        cases_file = self.storage_path / "cases.json"
        try:
            with open(cases_file, 'w', encoding='utf-8') as f:
                json.dump(self._cases_cache, f, ensure_ascii=False, indent=2)
            logger.debug(f"用例已保存到: {cases_file}")
        except Exception as e:
            logger.error(f"保存用例失败: {e}")
    
    def save_case_relationship(
        self,
        natural_case: NaturalLanguageCase,
        structured_case: StructuredTestCase,
        precise_case: PreciseTestCase
    ):
        """
        保存用例转换关系
        
        Args:
            natural_case: 自然语言用例
            structured_case: 结构化用例
            precise_case: 精准用例
        """
        case_id = f"{natural_case.name}_{natural_case.priority}"
        
        case_record = {
            "id": case_id,
            "natural_language": natural_case.to_dict(),
            "structured": structured_case.to_dict(),
            "precise": precise_case.to_dict(),
            "confidence": precise_case.avg_confidence,
            "last_success_time": None,
            "success_count": 0,
            "failure_count": 0,
            "created_at": datetime.now().isoformat(),
            "updated_at": datetime.now().isoformat(),
        }
        
        self._cases_cache[case_id] = case_record
        self._update_index(case_id, natural_case.name)
        self._save_cases()
        logger.info(f"用例转换关系已保存: {case_id}")
    
    def _update_index(self, case_id: str, case_name: str):
        """更新索引"""
        if case_name not in self._cases_index:
            self._cases_index[case_name] = []
        if case_id not in self._cases_index[case_name]:
            self._cases_index[case_name].append(case_id)
    
    async def find_precise_case(
        self,
        natural_case: NaturalLanguageCase
    ) -> Optional[PreciseTestCase]:
        """
        查找精准用例（如果存在）
        
        Args:
            natural_case: 自然语言用例
            
        Returns:
            PreciseTestCase 或 None
        """
        case_id = f"{natural_case.name}_{natural_case.priority}"
        
        # 精确匹配
        if case_id in self._cases_cache:
            case_record = self._cases_cache[case_id]
            precise_data = case_record.get("precise", {})
            if precise_data and case_record.get("confidence", 0) > 0.8:
                logger.info(f"找到精确匹配的精准用例: {case_id}")
                return self._rebuild_precise_case(precise_data)
        
        # 相似度匹配
        similar_cases = self._find_similar_cases(natural_case)
        if similar_cases:
            best_case = max(
                similar_cases,
                key=lambda c: (c.get("confidence", 0), c.get("last_success_time", ""))
            )
            if best_case.get("confidence", 0) > 0.8:
                logger.info(f"找到相似匹配的精准用例: {best_case.get('id')}")
                precise_data = best_case.get("precise", {})
                if precise_data:
                    return self._rebuild_precise_case(precise_data)
        
        return None
    
    def _rebuild_precise_case(self, precise_data: Dict[str, Any]) -> PreciseTestCase:
        """
        从字典重建 PreciseTestCase 对象
        
        Args:
            precise_data: 精准用例字典数据
            
        Returns:
            PreciseTestCase 对象
        """
        from test_framework.models.test_case import PreciseStep, ActionType
        
        # 重建步骤
        steps = []
        for step_data in precise_data.get("steps", []):
            try:
                action = ActionType(step_data.get("action", "click").lower())
            except ValueError:
                logger.warning(f"未知的操作类型: {step_data.get('action')}，跳过")
                continue
            
            step = PreciseStep(
                action=action,
                element_index=step_data.get("element_index"),
                element_selector=step_data.get("element_selector"),
                element_name=step_data.get("element_name"),
                value=step_data.get("value"),
                url=step_data.get("url"),
                assert_type=step_data.get("assert_type"),
                expected=step_data.get("expected"),
                confidence=step_data.get("confidence", 0.0),
                timeout=step_data.get("timeout"),
                failure_continue=step_data.get("failure_continue", False),
                query=step_data.get("query"),
                engine=step_data.get("engine"),
                new_tab=step_data.get("new_tab", False),
                keys=step_data.get("keys"),
                tab_id=step_data.get("tab_id"),
                coordinate_x=step_data.get("coordinate_x"),
                coordinate_y=step_data.get("coordinate_y"),
                down=step_data.get("down", True),
                pages=step_data.get("pages"),
                extract_links=step_data.get("extract_links", False),
                start_from_char=step_data.get("start_from_char", 0),
            )
            steps.append(step)
        
        # 重建用例
        precise_case = PreciseTestCase(
            name=precise_data.get("name", ""),
            priority=precise_data.get("priority", "P1"),
            description=precise_data.get("description", ""),
            steps=steps,
            assertions=precise_data.get("assertions", []),
            failure_continue=precise_data.get("failure_continue", False),
            avg_confidence=precise_data.get("avg_confidence", 0.0),
        )
        
        return precise_case
    
    def _find_similar_cases(self, natural_case: NaturalLanguageCase) -> List[Dict[str, Any]]:
        """查找相似用例（优化：使用索引加速）"""
        similar = []
        
        # 首先尝试通过名称索引快速查找
        candidate_ids = self._cases_index.get(natural_case.name, [])
        
        # 如果索引中没有，遍历所有用例
        if not candidate_ids:
            candidate_ids = list(self._cases_cache.keys())
        
        # 计算相似度（限制计算数量以提高性能）
        similarities = []
        for case_id in candidate_ids[:100]:  # 限制最多计算 100 个用例
            case_record = self._cases_cache[case_id]
            natural_data = case_record.get("natural_language", {})
            similarity = self.similarity_matcher.calculate_similarity(
                natural_case,
                NaturalLanguageCase.from_dict(natural_data)
            )
            if similarity > 0.7:  # 相似度阈值
                similarities.append((similarity, case_record))
        
        # 按相似度排序，返回前 10 个
        similarities.sort(key=lambda x: x[0], reverse=True)
        similar = [case_record for _, case_record in similarities[:10]]
        
        return similar
    
    def update_case_confidence(
        self,
        case_id: str,
        success: bool
    ):
        """
        更新用例可信度（自学习）
        
        Args:
            case_id: 用例 ID
            success: 是否成功
        """
        if case_id not in self._cases_cache:
            logger.warning(f"用例不存在: {case_id}")
            return
        
        case = self._cases_cache[case_id]
        
        if success:
            case["success_count"] = case.get("success_count", 0) + 1
            # 提高可信度
            current_confidence = case.get("confidence", 0.5)
            case["confidence"] = min(1.0, current_confidence + 0.1)
            case["last_success_time"] = datetime.now().isoformat()
        else:
            case["failure_count"] = case.get("failure_count", 0) + 1
            # 降低可信度
            current_confidence = case.get("confidence", 0.5)
            case["confidence"] = max(0.0, current_confidence - 0.1)
        
        case["updated_at"] = datetime.now().isoformat()
        self._save_cases()
        logger.debug(f"用例 {case_id} 可信度已更新: {case['confidence']:.2f}")
    
    async def update_case_success(self, step: PreciseStep, case_id: Optional[str] = None):
        """
        更新步骤成功（用于自学习）
        
        Args:
            step: 精准步骤
            case_id: 用例 ID（可选，如果不提供则尝试从步骤推断）
        """
        if case_id is None:
            # 尝试从存储的用例中找到匹配的用例
            # 这里简化处理，实际可能需要更复杂的匹配逻辑
            return
        
        if case_id not in self._cases_cache:
            logger.warning(f"用例不存在: {case_id}")
            return
        
        case = self._cases_cache[case_id]
        precise_data = case.get("precise", {})
        steps = precise_data.get("steps", [])
        
        # 更新对应步骤的可信度
        for step_data in steps:
            # 匹配步骤（通过 action 和 element_name）
            if (step_data.get("action") == step.action.value and 
                step_data.get("element_name") == step.element_name):
                # 如果步骤执行成功，提高可信度
                current_confidence = step_data.get("confidence", 0.5)
                step_data["confidence"] = min(1.0, current_confidence + 0.05)
                logger.debug(f"步骤可信度已更新: {current_confidence:.2f} -> {step_data['confidence']:.2f}")
                break
        
        # 重新计算平均可信度
        if steps:
            confidences = [s.get("confidence", 0) for s in steps if s.get("confidence", 0) > 0]
            if confidences:
                precise_data["avg_confidence"] = sum(confidences) / len(confidences)
                case["confidence"] = precise_data["avg_confidence"]
        
        case["updated_at"] = datetime.now().isoformat()
        self._save_cases()
    
    async def update_precise_case(self, step: PreciseStep, result: Any, case_id: Optional[str] = None):
        """
        更新精准用例（当 AI 辅助执行成功时）
        
        Args:
            step: 精准步骤（包含新的匹配信息）
            result: 执行结果
            case_id: 用例 ID（可选）
        """
        if case_id is None:
            return
        
        if case_id not in self._cases_cache:
            logger.warning(f"用例不存在: {case_id}")
            return
        
        case = self._cases_cache[case_id]
        precise_data = case.get("precise", {})
        steps = precise_data.get("steps", [])
        
        # 更新或添加步骤
        updated = False
        for step_data in steps:
            # 匹配步骤
            if (step_data.get("action") == step.action.value and 
                step_data.get("element_name") == step.element_name):
                # 更新步骤信息
                if step.element_index is not None:
                    step_data["element_index"] = step.element_index
                if step.element_selector:
                    step_data["element_selector"] = step.element_selector
                if step.confidence > step_data.get("confidence", 0):
                    step_data["confidence"] = step.confidence
                updated = True
                logger.debug(f"精准用例步骤已更新: {step.element_name}")
                break
        
        # 如果没找到匹配的步骤，添加新步骤
        if not updated and step.element_index is not None:
            steps.append({
                "action": step.action.value,
                "element_index": step.element_index,
                "element_selector": step.element_selector,
                "element_name": step.element_name,
                "value": step.value,
                "url": step.url,
                "confidence": step.confidence,
                "timeout": step.timeout,
                "failure_continue": step.failure_continue,
                "query": step.query,
                "engine": step.engine,
                "new_tab": step.new_tab,
                "keys": step.keys,
                "tab_id": step.tab_id,
                "coordinate_x": step.coordinate_x,
                "coordinate_y": step.coordinate_y,
                "down": step.down,
                "pages": step.pages,
                "extract_links": step.extract_links,
                "start_from_char": step.start_from_char,
            })
            logger.debug(f"精准用例新增步骤: {step.element_name}")
        
        # 重新计算平均可信度
        if steps:
            confidences = [s.get("confidence", 0) for s in steps if s.get("confidence", 0) > 0]
            if confidences:
                precise_data["avg_confidence"] = sum(confidences) / len(confidences)
                case["confidence"] = precise_data["avg_confidence"]
        
        precise_data["steps"] = steps
        case["precise"] = precise_data
        case["updated_at"] = datetime.now().isoformat()
        self._save_cases()
        logger.info(f"精准用例已更新: {case_id}, 平均可信度: {precise_data.get('avg_confidence', 0):.2f}")

