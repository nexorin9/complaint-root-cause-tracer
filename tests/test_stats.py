"""统计概览模块单元测试"""

import pytest

from src.classifier import ClassifiedCause, PriorityLevel
from src.models import Complaint
from src.reasoning import CausalityChain
from src.reporter import Recommendation, ReverseReport
from src.stats import (
    CategoryStats,
    DepartmentStats,
    KeywordStats,
    PriorityStats,
    StatisticsCollector,
    StatisticsOverview,
    TopKSelector,
    generate_statistics_markdown,
)


class TestPriorityStats:
    """PriorityStats 单元测试"""

    def test_to_dict(self):
        """测试转换为字典"""
        stats = PriorityStats(high=5, medium=10, low=15, total=30)
        result = stats.to_dict()

        assert result["high"] == 5
        assert result["medium"] == 10
        assert result["low"] == 15
        assert result["total"] == 30
        assert result["high_percentage"] == 16.67
        assert result["medium_percentage"] == 33.33
        assert result["low_percentage"] == 50.0

    def test_to_dict_zero_total(self):
        """测试零总数的情况"""
        stats = PriorityStats(high=0, medium=0, low=0, total=0)
        result = stats.to_dict()

        assert result["high_percentage"] == 0
        assert result["medium_percentage"] == 0
        assert result["low_percentage"] == 0


class TestStatisticsCollector:
    """StatisticsCollector 单元测试"""

    def setup_method(self):
        """测试前准备"""
        self.collector = StatisticsCollector()

    def _create_mock_complaint(self, dept: str, content: str = "测试投诉内容等待时间长") -> Complaint:
        """创建模拟投诉"""
        return Complaint(
            id="C001",
            timestamp="2026-03-01 10:00:00",
            complainant="张三",
            content=content,
            department=dept,
            handling_result="处理中"
        )

    def _create_mock_chain(self, level: int = 1, cause: str = "医生不足", effect: str = "等待时间长") -> CausalityChain:
        """创建模拟因果链"""
        return CausalityChain(
            level=level,
            effect=effect,
            cause=cause,
            upstream_chains=[],
            reasoning="测试推理"
        )

    def _create_mock_classified_cause(self, category_value: str = "process", level: int = 1) -> ClassifiedCause:
        """创建模拟已分类根因"""
        from src.taxonomy import RootCauseCategory, get_subtype
        chain = self._create_mock_chain(level=level)
        category = RootCauseCategory(category_value)
        subtype = get_subtype("appointment") if category_value == "process" else None
        return ClassifiedCause(
            chain=chain,
            category=category,
            subtype=subtype,
            confidence=0.8,
            matched_keywords=["等待"]
        )

    def _create_mock_report(self, dept: str = "内科", categories: dict = None) -> ReverseReport:
        """创建模拟报告"""
        if categories is None:
            categories = {"process": {"count": 2, "percentage": 100.0}}
        return ReverseReport(
            complaint_id="C001",
            complaint_content="测试投诉等待时间长",
            department=dept,
            complainant="张三",
            timestamp="2026-03-01 10:00:00",
            causality_chains=[self._create_mock_chain()],
            classified_causes=[],
            recommendations=[],
            category_distribution=categories
        )

    def test_collect_category_stats(self):
        """测试收集分类统计"""
        causes = [
            self._create_mock_classified_cause("process"),
            self._create_mock_classified_cause("process"),
            self._create_mock_classified_cause("system"),
        ]
        stats = self.collector.collect_category_stats(causes)

        assert len(stats) == 2
        process_stat = next(s for s in stats if s.category == "process")
        assert process_stat.count == 2
        assert process_stat.percentage == pytest.approx(66.67, rel=0.01)

    def test_collect_category_stats_empty(self):
        """测试空列表"""
        stats = self.collector.collect_category_stats([])
        assert stats == []

    def test_collect_department_stats(self):
        """测试收集科室统计"""
        reports = [
            self._create_mock_report("内科"),
            self._create_mock_report("内科"),
            self._create_mock_report("外科"),
        ]
        stats = self.collector.collect_department_stats(reports)

        assert len(stats) == 2
        assert stats[0].department == "内科"
        assert stats[0].count == 2
        assert stats[1].department == "外科"
        assert stats[1].count == 1

    def test_collect_department_stats_empty(self):
        """测试空列表"""
        stats = self.collector.collect_department_stats([])
        assert stats == []

    def test_collect_keyword_stats(self):
        """测试收集关键词统计"""
        reports = [
            self._create_mock_report(),
            self._create_mock_report(),
        ]
        stats = self.collector.collect_keyword_stats(reports)

        # 应该包含"等待"关键词（出现2次）
        waiting_stats = [s for s in stats if s.keyword == "等待"]
        assert len(waiting_stats) == 1
        assert waiting_stats[0].count == 2

    def test_collect_keyword_stats_empty(self):
        """测试空列表"""
        stats = self.collector.collect_keyword_stats([])
        assert stats == []

    def test_collect_priority_stats(self):
        """测试收集优先级统计"""
        causes = [
            self._create_mock_classified_cause(level=2),  # HIGH
            self._create_mock_classified_cause(level=2),  # HIGH
            self._create_mock_classified_cause(level=1),  # MEDIUM
            self._create_mock_classified_cause(level=0),  # LOW
        ]
        recommendations = [
            Recommendation(category="process", priority=PriorityLevel.HIGH, suggestion="建议1", reason="原因1"),
            Recommendation(category="system", priority=PriorityLevel.MEDIUM, suggestion="建议2", reason="原因2"),
        ]
        stats = self.collector.collect_priority_stats(causes, recommendations)

        assert stats.total == 4
        # 根据层级判断：level>=2为HIGH(2个), level==1为MEDIUM(1个), level==0为LOW(1个)
        assert stats.high == 2
        assert stats.medium == 1
        assert stats.low == 1

    def test_collect_chain_depth_distribution(self):
        """测试收集因果链深度分布"""
        chain1 = CausalityChain(level=1, effect="效果1", cause="原因1", upstream_chains=[], reasoning="")
        chain2 = CausalityChain(level=2, effect="效果2", cause="原因2", upstream_chains=[chain1], reasoning="")
        report = ReverseReport(
            complaint_id="C001",
            complaint_content="测试",
            department="内科",
            complainant="张三",
            timestamp="2026-03-01 10:00:00",
            causality_chains=[chain2]
        )
        depth_dist = self.collector._collect_chain_depth_distribution([report])

        assert depth_dist[1] == 1
        assert depth_dist[2] == 1

    def test_collect_top_subtypes(self):
        """测试收集最常见子类型"""
        causes = []
        for _ in range(3):
            causes.append(self._create_mock_classified_cause("process"))
        for _ in range(2):
            causes.append(self._create_mock_classified_cause("system"))

        top_subtypes = self.collector._collect_top_subtypes(causes)
        assert len(top_subtypes) <= 10
        assert top_subtypes[0][1] == 3  # appointment_flow 出现3次

    def test_collect_full_overview(self):
        """测试完整统计概览收集"""
        complaints = [self._create_mock_complaint("内科")]
        reports = [self._create_mock_report("内科")]
        causes = [self._create_mock_classified_cause("process")]
        recommendations = [
            Recommendation(category="process", priority=PriorityLevel.HIGH, suggestion="建议1", reason="原因1")
        ]

        overview = self.collector.collect(
            complaints=complaints,
            reports=reports,
            classified_causes=causes,
            recommendations=recommendations
        )

        assert overview.total_complaints == 1
        assert overview.successful_complaints == 1
        assert overview.failed_complaints == 0
        assert len(overview.category_stats) == 1
        assert len(overview.department_stats) == 1


class TestTopKSelector:
    """TopKSelector 单元测试"""

    def setup_method(self):
        """测试前准备"""
        self.selector = TopKSelector(k=3)

    def _create_category_stats(self) -> list:
        """创建测试用分类统计"""
        return [
            CategoryStats(category="process", label="流程", count=10, percentage=50.0),
            CategoryStats(category="system", label="系统", count=5, percentage=25.0),
            CategoryStats(category="personnel", label="人员", count=3, percentage=15.0),
            CategoryStats(category="management", label="管理", count=2, percentage=10.0),
        ]

    def _create_department_stats(self) -> list:
        """创建测试用科室统计"""
        return [
            DepartmentStats(department="内科", count=15, percentage=50.0),
            DepartmentStats(department="外科", count=8, percentage=26.67),
            DepartmentStats(department="儿科", count=5, percentage=16.67),
            DepartmentStats(department="急诊", count=2, percentage=6.67),
        ]

    def _create_keyword_stats(self) -> list:
        """创建测试用关键词统计"""
        return [
            KeywordStats(keyword="等待", count=20, categories={}),
            KeywordStats(keyword="态度", count=15, categories={}),
            KeywordStats(keyword="收费", count=10, categories={}),
            KeywordStats(keyword="药品", count=5, categories={}),
        ]

    def _create_recommendations(self) -> list:
        """创建测试用建议"""
        return [
            Recommendation(category="process", priority=PriorityLevel.HIGH, suggestion="高优先级建议", reason="原因1"),
            Recommendation(category="system", priority=PriorityLevel.MEDIUM, suggestion="中优先级建议", reason="原因2"),
            Recommendation(category="process", priority=PriorityLevel.LOW, suggestion="低优先级建议", reason="原因3"),
            Recommendation(category="process", priority=PriorityLevel.HIGH, suggestion="另一个高优先级", reason="原因4"),
        ]

    def test_select_top_categories(self):
        """测试提取 Top-K 分类"""
        stats = self._create_category_stats()
        result = self.selector.select_top_categories(stats)

        assert len(result) == 3
        assert result[0].category == "process"
        assert result[1].category == "system"
        assert result[2].category == "personnel"

    def test_select_top_categories_exceeds_k(self):
        """测试 k 值大于可用数量"""
        stats = self._create_category_stats()[:2]
        result = self.selector.select_top_categories(stats, k=10)
        assert len(result) == 2

    def test_select_top_departments(self):
        """测试提取 Top-K 科室"""
        stats = self._create_department_stats()
        result = self.selector.select_top_departments(stats)

        assert len(result) == 3
        assert result[0].department == "内科"
        assert result[1].department == "外科"
        assert result[2].department == "儿科"

    def test_select_top_keywords(self):
        """测试提取 Top-K 关键词"""
        stats = self._create_keyword_stats()
        result = self.selector.select_top_keywords(stats)

        assert len(result) == 3
        assert result[0].keyword == "等待"
        assert result[1].keyword == "态度"
        assert result[2].keyword == "收费"

    def test_select_top_recommendations(self):
        """测试提取 Top-K 高优先级建议"""
        recs = self._create_recommendations()
        result = self.selector.select_top_recommendations(recs, k=3)

        assert len(result) == 3
        # 高优先级应该排在最前
        assert result[0].priority == PriorityLevel.HIGH
        assert result[1].priority == PriorityLevel.HIGH
        assert result[2].priority == PriorityLevel.MEDIUM

    def test_select_top_recommendations_empty(self):
        """测试空建议列表"""
        result = self.selector.select_top_recommendations([])
        assert result == []

    def test_selector_default_k(self):
        """测试默认 k 值"""
        selector = TopKSelector(k=5)
        stats = self._create_category_stats()
        result = selector.select_top_categories(stats)
        assert len(result) == 4  # 只有4个，所以返回4个


class TestStatisticsOverview:
    """StatisticsOverview 单元测试"""

    def test_to_dict(self):
        """测试转换为字典"""
        overview = StatisticsOverview(
            total_complaints=10,
            successful_complaints=8,
            failed_complaints=2,
            category_stats=[
                CategoryStats(category="process", label="流程", count=5, percentage=50.0)
            ],
            department_stats=[
                DepartmentStats(department="内科", count=5, percentage=50.0)
            ],
            keyword_stats=[
                KeywordStats(keyword="等待", count=3, categories={})
            ],
            priority_stats=PriorityStats(high=2, medium=3, low=0, total=5),
            chain_depth_distribution={1: 3, 2: 2},
            top_subtypes=[("appointment_flow", 3)]
        )

        result = overview.to_dict()

        assert result["total_complaints"] == 10
        assert result["successful_complaints"] == 8
        assert result["failed_complaints"] == 2
        assert result["success_rate"] == 80.0
        assert len(result["category_stats"]) == 1
        assert len(result["department_stats"]) == 1
        assert len(result["keyword_stats"]) == 1
        assert result["priority_stats"]["high"] == 2
        assert result["chain_depth_distribution"] == {1: 3, 2: 2}


class TestGenerateMarkdown:
    """生成 Markdown 测试"""

    def test_generate_statistics_markdown(self):
        """测试生成 Markdown 统计报告"""
        overview = StatisticsOverview(
            total_complaints=10,
            successful_complaints=8,
            failed_complaints=2,
            category_stats=[
                CategoryStats(category="process", label="流程", count=5, percentage=50.0)
            ],
            department_stats=[
                DepartmentStats(department="内科", count=5, percentage=50.0)
            ],
            keyword_stats=[
                KeywordStats(keyword="等待", count=3, categories={})
            ],
            priority_stats=PriorityStats(high=2, medium=3, low=0, total=5),
            chain_depth_distribution={},
            top_subtypes=[]
        )

        md = generate_statistics_markdown(overview)

        assert "# 投诉分析统计概览" in md
        assert "总投诉数" in md
        assert "成功" in md
        assert "失败" in md
        assert "根因分类分布" in md
        assert "流程" in md
        assert "科室分布" in md
        assert "热门关键词" in md
        assert "优先级分布" in md
