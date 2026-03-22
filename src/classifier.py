"""根因分类器模块 - 将因果链分类到根因分类体系"""

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from src.reasoning import CausalityChain
from src.taxonomy import (
    DEPARTMENT_TO_CAUSES,
    RootCauseCategory,
    RootCauseSubType,
    get_subtype,
    match_subtype_by_keywords,
)


@dataclass
class ClassifiedCause:
    """已分类的根因

    属性:
        chain: 原始因果链
        category: 根因大类
        subtype: 根因子类
        confidence: 分类置信度 (0-1)
        matched_keywords: 匹配到的关键词列表
    """
    chain: CausalityChain
    category: RootCauseCategory
    subtype: RootCauseSubType | None
    confidence: float
    matched_keywords: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "level": self.chain.level,
            "effect": self.chain.effect,
            "cause": self.chain.cause,
            "reasoning": self.chain.reasoning,
            "category": self.category.value,
            "category_label": self.category.label,
            "subtype": self.subtype.to_dict() if self.subtype else None,
            "confidence": self.confidence,
            "matched_keywords": self.matched_keywords
        }


class RootCauseClassifier:
    """根因分类器

    将因果链输出结果分类到根因分类体系。
    """

    def __init__(self, department: str = ""):
        """初始化根因分类器

        Args:
            department: 被投诉科室（可选，用于辅助分类）
        """
        self.department = department

    def classify_chain(self, chain: CausalityChain) -> ClassifiedCause:
        """将单条因果链分类到根因类别

        Args:
            chain: 因果链对象

        Returns:
            ClassifiedCause 分类结果
        """
        cause_text = chain.cause
        effect_text = chain.effect

        # 合并cause和effect文本进行分析
        combined_text = f"{cause_text} {effect_text}"

        # 尝试通过关键词匹配
        matched_subtypes = match_subtype_by_keywords(combined_text)

        if matched_subtypes:
            # 取匹配度最高的子类型
            primary_match = matched_subtypes[0]
            category = primary_match.category
            confidence = min(0.9, 0.5 + 0.1 * len(matched_subtypes))
            keywords = [k for st in matched_subtypes for k in st.keywords if k in combined_text]
        else:
            # 关键词匹配失败，使用LLM推断（这里用规则推断作为fallback）
            category, confidence = self._infer_category(combined_text)
            primary_match = None
            keywords = []

        return ClassifiedCause(
            chain=chain,
            category=category,
            subtype=primary_match,
            confidence=confidence,
            matched_keywords=keywords
        )

    def _infer_category(self, text: str) -> tuple[RootCauseCategory, float]:
        """根据文本内容推断根因类别

        Args:
            text: 待分析文本

        Returns:
            (推断的类别, 置信度)
        """
        text_lower = text.lower()

        # 流程相关关键词
        process_keywords = ["流程", "排队", "等待", "预约", "挂号", "就诊", "入院", "出院", "转科", "检查"]
        # 系统相关关键词
        system_keywords = ["系统", "HIS", "LIS", "PACS", "EMR", "软件", "宕机", "崩溃", "故障", "网络"]
        # 人员相关关键词
        personnel_keywords = ["医生", "护士", "药师", "技师", "收费员", "态度", "服务", "冷漠", "不耐烦"]
        # 管理相关关键词
        management_keywords = ["管理", "排班", "培训", "监督", "制度", "政策", "沟通", "协调", "绩效", "资源"]

        scores: dict[RootCauseCategory, float] = {
            RootCauseCategory.PROCESS: 0.0,
            RootCauseCategory.SYSTEM: 0.0,
            RootCauseCategory.PERSONNEL: 0.0,
            RootCauseCategory.MANAGEMENT: 0.0
        }

        for kw in process_keywords:
            if kw in text_lower:
                scores[RootCauseCategory.PROCESS] += 0.2

        for kw in system_keywords:
            if kw in text_lower:
                scores[RootCauseCategory.SYSTEM] += 0.2

        for kw in personnel_keywords:
            if kw in text_lower:
                scores[RootCauseCategory.PERSONNEL] += 0.2

        for kw in management_keywords:
            if kw in text_lower:
                scores[RootCauseCategory.MANAGEMENT] += 0.2

        # 如果科室已知，根据科室-根因映射辅助判断
        if self.department and self.department in DEPARTMENT_TO_CAUSES:
            related_causes = DEPARTMENT_TO_CAUSES[self.department]
            for cause_key in related_causes:
                subtype = get_subtype(cause_key)
                if subtype:
                    for kw in subtype.keywords:
                        if kw in text_lower:
                            scores[subtype.category] += 0.15

        # 返回得分最高的类别
        max_category = max(scores, key=lambda k: scores.get(k, 0))
        max_score = scores[max_category]

        if max_score == 0:
            # 默认归类为流程问题
            return RootCauseCategory.PROCESS, 0.3

        return max_category, min(0.85, max_score)

    def classify_chains(self, chains: list[CausalityChain]) -> list[ClassifiedCause]:
        """批量分类因果链

        Args:
            chains: 因果链列表

        Returns:
            分类结果列表
        """
        return [self.classify_chain(chain) for chain in chains]

    def classify_report(
        self,
        chains: list[CausalityChain]
    ) -> dict[str, Any]:
        """对完整报告进行整体分类汇总

        Args:
            chains: 因果链列表

        Returns:
            包含分类汇总信息的字典
        """
        # 展平所有层级的因果链
        all_chains = self._flatten_chains(chains)

        # 重新分类所有链
        all_classified = [self.classify_chain(c) for c in all_chains]

        # 统计各类别数量
        category_counts: dict[str, int] = {}
        subtype_counts: dict[str, int] = {}

        for cc in all_classified:
            cat_key = cc.category.value
            category_counts[cat_key] = category_counts.get(cat_key, 0) + 1

            if cc.subtype:
                subtype_key = cc.subtype.code
                subtype_counts[subtype_key] = subtype_counts.get(subtype_key, 0) + 1

        # 计算占比
        total = len(all_classified) if all_classified else 1
        category_distribution = {
            k: {
                "count": v,
                "percentage": round(v / total * 100, 2)
            }
            for k, v in category_counts.items()
        }

        # 找出主要根因（出现最多的类别）
        primary_category = max(category_counts, key=lambda k: category_counts.get(k, 0)) if category_counts else None

        # 按类别分组展示因果链
        chains_by_category: dict[str, list[dict]] = {}
        for cc in all_classified:
            cat_key = cc.category.value
            if cat_key not in chains_by_category:
                chains_by_category[cat_key] = []
            chains_by_category[cat_key].append(cc.to_dict())

        return {
            "total_chains": len(all_classified),
            "category_distribution": category_distribution,
            "subtype_distribution": subtype_counts,
            "primary_category": primary_category,
            "chains_by_category": chains_by_category,
            "classified_causes": [cc.to_dict() for cc in all_classified]
        }

    def get_category_distribution(
        self,
        chains: list[CausalityChain]
    ) -> dict[str, dict[str, Any]]:
        """统计各分类占比

        Args:
            chains: 因果链列表

        Returns:
            分类分布统计字典
        """
        all_chains = self._flatten_chains(chains)
        classified = [self.classify_chain(c) for c in all_chains]

        counts: dict[str, int] = {}
        for cc in classified:
            key = cc.category.value
            counts[key] = counts.get(key, 0) + 1

        total = len(classified) if classified else 1
        return {
            k: {
                "count": v,
                "percentage": round(v / total * 100, 2),
                "label": RootCauseCategory(k).label
            }
            for k, v in counts.items()
        }

    def _flatten_chains(self, chains: list[CausalityChain]) -> list[CausalityChain]:
        """将嵌套的因果链展平为列表

        Args:
            chains: 嵌套的因果链列表

        Returns:
            展平后的因果链列表
        """
        result: list[CausalityChain] = []

        def flatten(chain: CausalityChain) -> None:
            result.append(chain)
            for upstream in chain.upstream_chains:
                flatten(upstream)

        for chain in chains:
            flatten(chain)

        return result


class PriorityLevel(Enum):
    """优先级枚举"""
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"

    def __str__(self) -> str:
        return self.value


class PriorityAssigner:
    """根因优先级分配器

    为根因分配处理优先级（高/中/低）。
    """

    # 高优先级根因子类型
    HIGH_PRIORITY_SUBTYPES = {
        "safety",  # 安全管理
        "insurance",  # 医保系统
        "his",  # HIS系统故障
    }

    # 高优先级关键词
    HIGH_PRIORITY_KEYWORDS = [
        "安全", "事故", "危险", "医保", "报销", "宕机", "崩溃", "数据丢失",
        "延误治疗", "危及生命", "错误诊断"
    ]

    def __init__(self):
        """初始化优先级分配器"""
        pass

    def assign_priority(self, classified_cause: ClassifiedCause) -> PriorityLevel:
        """为已分类的根因分配优先级

        Args:
            classified_cause: 已分类的根因

        Returns:
            优先级级别
        """
        # 子类型优先级
        if classified_cause.subtype:
            subtype_key = classified_cause.subtype.code.lower()
            if subtype_key in self.HIGH_PRIORITY_SUBTYPES:
                return PriorityLevel.HIGH

        # 关键词优先级
        cause_text = classified_cause.chain.cause.lower()
        effect_text = classified_cause.chain.effect.lower()
        combined = f"{cause_text} {effect_text}"

        for keyword in self.HIGH_PRIORITY_KEYWORDS:
            if keyword in combined:
                return PriorityLevel.HIGH

        # 层级较高的根因优先级较高
        if classified_cause.chain.level >= 2:
            return PriorityLevel.HIGH
        if classified_cause.chain.level == 1:
            return PriorityLevel.MEDIUM

        # 置信度低于0.5降低优先级
        if classified_cause.confidence < 0.5:
            return PriorityLevel.LOW

        return PriorityLevel.MEDIUM

    def assign_priorities(
        self,
        classified_causes: list[ClassifiedCause]
    ) -> list[tuple[ClassifiedCause, PriorityLevel]]:
        """批量分配优先级

        Args:
            classified_causes: 已分类的根因列表

        Returns:
            (根因, 优先级) 元组列表
        """
        return [(cc, self.assign_priority(cc)) for cc in classified_causes]

    def get_priority_stats(
        self,
        classified_causes: list[ClassifiedCause]
    ) -> dict[str, dict[str, Any]]:
        """获取优先级统计信息

        Args:
            classified_causes: 已分类的根因列表

        Returns:
            优先级统计字典
        """
        prioritized = self.assign_priorities(classified_causes)

        stats: dict[str, dict[str, Any]] = {
            "high": {"count": 0, "items": []},
            "medium": {"count": 0, "items": []},
            "low": {"count": 0, "items": []}
        }

        for cc, priority in prioritized:
            p_key = priority.value
            stats[p_key]["count"] += 1
            stats[p_key]["items"].append(cc.to_dict())

        return stats
