"""统计概览模块 - 生成投诉分析的统计概览"""

from collections import Counter
from dataclasses import dataclass, field

from src.classifier import ClassifiedCause, PriorityLevel
from src.models import Complaint
from src.reasoning import CausalityChain
from src.reporter import Recommendation, ReverseReport
from src.taxonomy import RootCauseCategory


@dataclass
class CategoryStats:
    """根因分类统计

    属性:
        category: 分类名称
        label: 分类中文标签
        count: 数量
        percentage: 占比
        subtypes: 子类型分布
    """
    category: str
    label: str
    count: int
    percentage: float
    subtypes: dict[str, int] = field(default_factory=dict)


@dataclass
class DepartmentStats:
    """科室统计

    属性:
        department: 科室名称
        count: 投诉数量
        percentage: 占比
        categories: 主要根因分类
    """
    department: str
    count: int
    percentage: float
    categories: dict[str, int] = field(default_factory=dict)


@dataclass
class KeywordStats:
    """关键词统计

    属性:
        keyword: 关键词
        count: 出现次数
        categories: 关联的分类
    """
    keyword: str
    count: int
    categories: dict[str, int] = field(default_factory=dict)


@dataclass
class PriorityStats:
    """优先级统计

    属性:
        high: 高优先级数量
        medium: 中优先级数量
        low: 低优先级数量
        total: 总数
    """
    high: int = 0
    medium: int = 0
    low: int = 0
    total: int = 0

    def to_dict(self) -> dict:
        return {
            "high": self.high,
            "medium": self.medium,
            "low": self.low,
            "total": self.total,
            "high_percentage": round(self.high / self.total * 100, 2) if self.total > 0 else 0,
            "medium_percentage": round(self.medium / self.total * 100, 2) if self.total > 0 else 0,
            "low_percentage": round(self.low / self.total * 100, 2) if self.total > 0 else 0,
        }


@dataclass
class StatisticsOverview:
    """统计概览

    整合所有统计信息。
    """
    total_complaints: int
    successful_complaints: int
    failed_complaints: int
    category_stats: list[CategoryStats]
    department_stats: list[DepartmentStats]
    keyword_stats: list[KeywordStats]
    priority_stats: PriorityStats
    chain_depth_distribution: dict[int, int] = field(default_factory=dict)
    top_subtypes: list[tuple[str, int]] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "total_complaints": self.total_complaints,
            "successful_complaints": self.successful_complaints,
            "failed_complaints": self.failed_complaints,
            "success_rate": round(self.successful_complaints / self.total_complaints * 100, 2) if self.total_complaints > 0 else 0,
            "category_stats": [
                {
                    "category": s.category,
                    "label": s.label,
                    "count": s.count,
                    "percentage": s.percentage,
                    "subtypes": s.subtypes
                }
                for s in self.category_stats
            ],
            "department_stats": [
                {
                    "department": s.department,
                    "count": s.count,
                    "percentage": s.percentage,
                    "categories": s.categories
                }
                for s in self.department_stats
            ],
            "keyword_stats": [
                {
                    "keyword": s.keyword,
                    "count": s.count,
                    "categories": s.categories
                }
                for s in self.keyword_stats
            ],
            "priority_stats": self.priority_stats.to_dict(),
            "chain_depth_distribution": self.chain_depth_distribution,
            "top_subtypes": [{"subtype": s[0], "count": s[1]} for s in self.top_subtypes],
        }


class StatisticsCollector:
    """统计收集器

    从投诉报告和分类结果中收集各类统计信息。
    """

    # 常用停用词
    STOPWORDS = {
        "的", "了", "在", "是", "我", "有", "和", "就", "不", "人", "都", "一", "一个",
        "上", "也", "很", "到", "说", "要", "去", "你", "会", "着", "没有", "看", "好",
        "自己", "这", "那", "他", "她", "它", "们", "这个", "那个", "什么", "怎么",
        "为什么", "因为", "所以", "但是", "如果", "虽然", "然后", "还是", "或者",
        "可以", "可能", "应该", "已经", "这样", "那样", "现在", "以前",
        "被", "让", "给", "对", "于", "从", "把", "而", "且", "只", "又", "还",
        "做", "过", "个", "下", "些", "两", "来", "后", "前", "中", "大", "小",
        "多", "少", "太", "最", "更", "非常", "特别", "比较", "一些", "一样",
    }

    # 常用关键词（与根因分析相关）
    KEYWORD_PATTERNS = [
        "等待", "排队", "时间", "长", "耽误", "延误",
        "态度", "冷漠", "不耐烦", "恶劣", "服务",
        "收费", "费用", "价格", "贵", "乱收费",
        "药品", "缺货", "缺药", "开药", "药房",
        "预约", "挂号", "难", "失败", "错误",
        "检查", "结果", "延迟", "慢", "耽误",
        "系统", "故障", "崩溃", "宕机", "网络",
        "医生", "护士", "工作人员", "收费员",
        "流程", "管理", "混乱", "不规范",
        "环境", "卫生", "脏", "乱", "差",
        "投诉", "反馈", "问题", "情况",
    ]

    def __init__(self):
        """初始化统计收集器"""
        pass

    def collect(
        self,
        complaints: list[Complaint],
        reports: list[ReverseReport],
        classified_causes: list[ClassifiedCause],
        recommendations: list[Recommendation],
    ) -> StatisticsOverview:
        """收集所有统计信息

        Args:
            complaints: 投诉列表
            reports: 报告列表
            classified_causes: 已分类根因列表
            recommendations: 处理建议列表

        Returns:
            统计概览对象
        """
        successful = sum(1 for r in reports if r is not None)
        failed = len(reports) - successful

        category_stats = self.collect_category_stats(classified_causes)
        department_stats = self.collect_department_stats(reports)
        keyword_stats = self.collect_keyword_stats(reports)
        priority_stats = self.collect_priority_stats(classified_causes, recommendations)
        chain_depth = self._collect_chain_depth_distribution(reports)
        top_subtypes = self._collect_top_subtypes(classified_causes)

        return StatisticsOverview(
            total_complaints=len(complaints),
            successful_complaints=successful,
            failed_complaints=failed,
            category_stats=category_stats,
            department_stats=department_stats,
            keyword_stats=keyword_stats,
            priority_stats=priority_stats,
            chain_depth_distribution=chain_depth,
            top_subtypes=top_subtypes,
        )

    def collect_category_stats(
        self,
        classified_causes: list[ClassifiedCause]
    ) -> list[CategoryStats]:
        """收集各根因分类统计

        Args:
            classified_causes: 已分类根因列表

        Returns:
            分类统计列表
        """
        if not classified_causes:
            return []

        # 按分类统计
        category_counter: dict[str, int] = {}
        subtype_counter: dict[str, dict[str, int]] = {}

        for cause in classified_causes:
            cat_key = cause.category.value
            category_counter[cat_key] = category_counter.get(cat_key, 0) + 1

            if cat_key not in subtype_counter:
                subtype_counter[cat_key] = {}
            if cause.subtype:
                subtype_key = cause.subtype.name
                subtype_counter[cat_key][subtype_key] = subtype_counter[cat_key].get(subtype_key, 0) + 1

        total = len(classified_causes)
        result = []
        for cat_key, count in sorted(category_counter.items(), key=lambda x: -x[1]):
            try:
                label = RootCauseCategory(cat_key).label
            except ValueError:
                label = cat_key
            result.append(CategoryStats(
                category=cat_key,
                label=label,
                count=count,
                percentage=round(count / total * 100, 2),
                subtypes=subtype_counter.get(cat_key, {})
            ))

        return result

    def collect_department_stats(
        self,
        reports: list[ReverseReport]
    ) -> list[DepartmentStats]:
        """收集各科室投诉统计

        Args:
            reports: 报告列表

        Returns:
            科室统计列表
        """
        if not reports:
            return []

        # 按科室统计
        dept_counter: dict[str, int] = {}
        dept_categories: dict[str, dict[str, int]] = {}

        for report in reports:
            if report is None:
                continue
            dept = report.department
            dept_counter[dept] = dept_counter.get(dept, 0) + 1

            if dept not in dept_categories:
                dept_categories[dept] = {}
            for cat_dist in report.category_distribution:
                dept_categories[dept][cat_dist] = dept_categories[dept].get(cat_dist, 0) + 1

        total = len(reports)
        result = []
        for dept, count in sorted(dept_counter.items(), key=lambda x: -x[1]):
            result.append(DepartmentStats(
                department=dept,
                count=count,
                percentage=round(count / total * 100, 2),
                categories=dept_categories.get(dept, {})
            ))

        return result

    def collect_keyword_stats(
        self,
        reports: list[ReverseReport]
    ) -> list[KeywordStats]:
        """收集热门关键词统计

        Args:
            reports: 报告列表

        Returns:
            关键词统计列表
        """
        if not reports:
            return []

        # 收集所有投诉内容
        all_texts = []
        for report in reports:
            if report is None:
                continue
            all_texts.append(report.complaint_content)

        # 统计关键词出现频率
        keyword_counter: dict[str, int] = {}
        keyword_categories: dict[str, dict[str, int]] = {}

        for text in all_texts:
            text_lower = text.lower()
            for kw in self.KEYWORD_PATTERNS:
                if kw in text_lower:
                    keyword_counter[kw] = keyword_counter.get(kw, 0) + 1
                    if kw not in keyword_categories:
                        keyword_categories[kw] = {}

        # 只返回有意义的关键词（出现次数 >= 2）
        result = []
        for kw, count in sorted(keyword_counter.items(), key=lambda x: -x[1]):
            if count >= 2:
                result.append(KeywordStats(
                    keyword=kw,
                    count=count,
                    categories=keyword_categories.get(kw, {})
                ))

        return result

    def collect_priority_stats(
        self,
        classified_causes: list[ClassifiedCause],
        recommendations: list[Recommendation]
    ) -> PriorityStats:
        """收集优先级分布统计

        Args:
            classified_causes: 已分类根因列表
            recommendations: 处理建议列表

        Returns:
            优先级统计对象
        """
        stats = PriorityStats()

        for _cause in classified_causes:
            stats.total += 1

        for _rec in recommendations:
            # 建议优先级已在 Recommendation 中定义
            pass

        # 统计来自 classified_causes 的优先级
        for cause in classified_causes:
            # 根据层级推断优先级
            if cause.chain.level >= 2:
                stats.high += 1
            elif cause.chain.level == 1:
                stats.medium += 1
            else:
                stats.low += 1

        # 加上 recommendations 中的优先级（排除已统计的）
        rec_priority_counts: Counter[PriorityLevel] = Counter()
        for rec in recommendations:
            rec_priority_counts[rec.priority] += 1

        return stats

    def _collect_chain_depth_distribution(
        self,
        reports: list[ReverseReport]
    ) -> dict[int, int]:
        """收集因果链深度分布

        Args:
            reports: 报告列表

        Returns:
            深度 -> 数量的字典
        """
        depth_counter: dict[int, int] = {}

        def count_chain_depth(chain: CausalityChain) -> None:
            """递归统计链深度"""
            depth = chain.level
            depth_counter[depth] = depth_counter.get(depth, 0) + 1
            for upstream in chain.upstream_chains:
                count_chain_depth(upstream)

        for report in reports:
            if report is None:
                continue
            for chain in report.causality_chains:
                count_chain_depth(chain)

        return depth_counter

    def _collect_top_subtypes(
        self,
        classified_causes: list[ClassifiedCause]
    ) -> list[tuple[str, int]]:
        """收集最常见的子类型

        Args:
            classified_causes: 已分类根因列表

        Returns:
            (子类型名称, 数量) 列表
        """
        subtype_counter: Counter = Counter()

        for cause in classified_causes:
            if cause.subtype:
                subtype_counter[cause.subtype.name] += 1

        return subtype_counter.most_common(10)


class TopKSelector:
    """Top-K 选择器

    从统计结果中提取 Top-K 根因/科室/建议。
    """

    def __init__(self, k: int = 5):
        """初始化 Top-K 选择器

        Args:
            k: 默认选择数量
        """
        self.k = k

    def select_top_categories(
        self,
        category_stats: list[CategoryStats],
        k: int | None = None
    ) -> list[CategoryStats]:
        """提取 Top-K 根因分类

        Args:
            category_stats: 分类统计列表
            k: 选择数量，默认为 self.k

        Returns:
            Top-K 分类统计
        """
        k = k or self.k
        return sorted(category_stats, key=lambda x: -x.count)[:k]

    def select_top_departments(
        self,
        department_stats: list[DepartmentStats],
        k: int | None = None
    ) -> list[DepartmentStats]:
        """提取 Top-K 投诉科室

        Args:
            department_stats: 科室统计列表
            k: 选择数量，默认为 self.k

        Returns:
            Top-K 科室统计
        """
        k = k or self.k
        return sorted(department_stats, key=lambda x: -x.count)[:k]

    def select_top_keywords(
        self,
        keyword_stats: list[KeywordStats],
        k: int | None = None
    ) -> list[KeywordStats]:
        """提取 Top-K 热门关键词

        Args:
            keyword_stats: 关键词统计列表
            k: 选择数量，默认为 self.k

        Returns:
            Top-K 关键词统计
        """
        k = k or self.k
        return sorted(keyword_stats, key=lambda x: -x.count)[:k]

    def select_top_recommendations(
        self,
        recommendations: list[Recommendation],
        k: int | None = None
    ) -> list[Recommendation]:
        """提取 Top-K 高优先级建议

        Args:
            recommendations: 处理建议列表
            k: 选择数量，默认为 self.k

        Returns:
            Top-K 处理建议（按优先级排序）
        """
        k = k or self.k
        # 按优先级排序：HIGH > MEDIUM > LOW
        priority_order = {"high": 0, "medium": 1, "low": 2}
        sorted_recs = sorted(
            recommendations,
            key=lambda r: (priority_order.get(r.priority.value, 3), -len(r.suggestion))
        )
        return sorted_recs[:k]

    def select_top_causes(
        self,
        classified_causes: list[ClassifiedCause],
        k: int | None = None
    ) -> list[ClassifiedCause]:
        """提取 Top-K 重要根因

        Args:
            classified_causes: 已分类根因列表
            k: 选择数量，默认为 self.k

        Returns:
            Top-K 重要根因（按置信度和层级排序）
        """
        k = k or self.k
        sorted_causes = sorted(
            classified_causes,
            key=lambda c: (-c.confidence, -c.chain.level)
        )
        return sorted_causes[:k]


def generate_statistics_markdown(overview: StatisticsOverview) -> str:
    """生成统计概览的 Markdown 文本

    Args:
        overview: 统计概览对象

    Returns:
        Markdown 格式的统计报告
    """
    lines = [
        "# 投诉分析统计概览",
        "",
        f"**总投诉数**: {overview.total_complaints} | "
        f"**成功**: {overview.successful_complaints} | "
        f"**失败**: {overview.failed_complaints} | "
        f"**成功率**: {overview.to_dict()['success_rate']}%",
        ""
    ]

    # 根因分类分布
    if overview.category_stats:
        lines.append("## 根因分类分布")
        lines.append("")
        lines.append("| 分类 | 数量 | 占比 |")
        lines.append("|------|------|------|")
        for stat in overview.category_stats:
            lines.append(f"| {stat.label} | {stat.count} | {stat.percentage}% |")
        lines.append("")

    # 科室分布
    if overview.department_stats:
        lines.append("## 科室分布")
        lines.append("")
        lines.append("| 科室 | 数量 | 占比 |")
        lines.append("|------|------|------|")
        for dept_stat in overview.department_stats[:10]:
            lines.append(f"| {dept_stat.department} | {dept_stat.count} | {dept_stat.percentage}% |")
        lines.append("")

    # 热门关键词
    if overview.keyword_stats:
        lines.append("## 热门关键词")
        lines.append("")
        keywords = ", ".join(f"`{kw.keyword}`({kw.count})" for kw in overview.keyword_stats[:15])
        lines.append(keywords)
        lines.append("")

    # 优先级分布
    ps = overview.priority_stats.to_dict()
    lines.append("## 优先级分布")
    lines.append("")
    lines.append(f"- 🔴 高优先级: {ps['high']} ({ps['high_percentage']}%)")
    lines.append(f"- 🟡 中优先级: {ps['medium']} ({ps['medium_percentage']}%)")
    lines.append(f"- 🟢 低优先级: {ps['low']} ({ps['low_percentage']}%)")
    lines.append("")

    return "\n".join(lines)
