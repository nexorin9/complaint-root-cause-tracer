"""报告生成器单元测试"""

import pytest
from datetime import datetime
from unittest.mock import MagicMock, patch

from src.models import Complaint
from src.reasoning import CausalityChain
from src.classifier import ClassifiedCause, PriorityLevel
from src.taxonomy import RootCauseCategory, RootCauseSubType
from src.reporter import (
    Recommendation,
    ReverseReport,
    ReportGenerator
)


class TestRecommendation:
    """Recommendation 数据类测试"""

    def test_to_dict(self):
        """测试 Recommendation.to_dict()"""
        rec = Recommendation(
            category="process",
            priority=PriorityLevel.HIGH,
            suggestion="优化预约流程",
            reason="减少患者等待时间"
        )
        result = rec.to_dict()

        assert result["category"] == "process"
        assert result["priority"] == "high"
        assert result["suggestion"] == "优化预约流程"
        assert result["reason"] == "减少患者等待时间"


class TestReverseReport:
    """ReverseReport 数据类测试"""

    def test_create_report(self):
        """测试创建反向报告"""
        report = ReverseReport(
            complaint_id="C001",
            complaint_content="等待时间太长",
            department="内科",
            complainant="张三",
            timestamp="2024-01-01 10:00:00"
        )

        assert report.complaint_id == "C001"
        assert report.complaint_content == "等待时间太长"
        assert report.department == "内科"
        assert len(report.causality_chains) == 0
        assert len(report.recommendations) == 0

    def test_add_chain(self):
        """测试添加因果链"""
        report = ReverseReport(
            complaint_id="C001",
            complaint_content="等待时间太长",
            department="内科",
            complainant="张三",
            timestamp="2024-01-01 10:00:00"
        )

        chain = CausalityChain(
            level=0,
            effect="等待超过2小时",
            cause="医生资源不足",
            reasoning="由于患者流量大导致"
        )
        report.add_chain(chain)

        assert len(report.causality_chains) == 1
        assert report.causality_chains[0].cause == "医生资源不足"

    def test_add_recommendation(self):
        """测试添加建议"""
        report = ReverseReport(
            complaint_id="C001",
            complaint_content="等待时间太长",
            department="内科",
            complainant="张三",
            timestamp="2024-01-01 10:00:00"
        )

        rec = Recommendation(
            category="process",
            priority=PriorityLevel.HIGH,
            suggestion="增加医生排班",
            reason="应对高峰时段"
        )
        report.add_recommendation(rec)

        assert len(report.recommendations) == 1
        assert report.recommendations[0].suggestion == "增加医生排班"

    def test_get_summary_empty(self):
        """测试空报告摘要"""
        report = ReverseReport(
            complaint_id="C001",
            complaint_content="等待时间太长",
            department="内科",
            complainant="张三",
            timestamp="2024-01-01 10:00:00"
        )

        summary = report.get_summary()
        assert "C001" in summary
        assert "0" in summary  # 0条因果链

    def test_get_summary_with_data(self):
        """测试有数据的报告摘要"""
        report = ReverseReport(
            complaint_id="C001",
            complaint_content="等待时间太长",
            department="内科",
            complainant="张三",
            timestamp="2024-01-01 10:00:00"
        )

        chain = CausalityChain(
            level=0,
            effect="等待超过2小时",
            cause="医生资源不足",
            reasoning="由于患者流量大导致"
        )
        report.add_chain(chain)

        subtype = RootCauseSubType(
            code="P002",
            name="就诊流程",
            category=RootCauseCategory.PROCESS,
            description="就诊环节存在问题"
        )
        classified = ClassifiedCause(
            chain=chain,
            category=RootCauseCategory.PROCESS,
            subtype=subtype,
            confidence=0.8,
            matched_keywords=["等待", "排队"]
        )
        report.add_classified_cause(classified)

        rec = Recommendation(
            category="process",
            priority=PriorityLevel.HIGH,
            suggestion="增加医生排班"
        )
        report.add_recommendation(rec)

        summary = report.get_summary()
        assert "1" in summary  # 1条因果链
        assert "1" in summary  # 1个根因

    def test_to_dict(self):
        """测试转换为字典"""
        report = ReverseReport(
            complaint_id="C001",
            complaint_content="等待时间太长",
            department="内科",
            complainant="张三",
            timestamp="2024-01-01 10:00:00"
        )

        chain = CausalityChain(
            level=0,
            effect="等待超过2小时",
            cause="医生资源不足",
            reasoning="由于患者流量大导致"
        )
        report.add_chain(chain)

        result = report.to_dict()

        assert result["complaint_id"] == "C001"
        assert result["complaint_content"] == "等待时间太长"
        assert len(result["causality_chains"]) == 1
        assert "created_at" in result

    def test_to_json(self):
        """测试序列化为JSON"""
        report = ReverseReport(
            complaint_id="C001",
            complaint_content="等待时间太长",
            department="内科",
            complainant="张三",
            timestamp="2024-01-01 10:00:00"
        )

        json_str = report.to_json()

        assert "C001" in json_str
        assert "等待时间太长" in json_str
        assert "causality_chains" in json_str


class TestReportGenerator:
    """ReportGenerator 测试"""

    def test_generate_basic(self):
        """测试生成基本报告"""
        generator = ReportGenerator()

        complaint = Complaint(
            id="C001",
            timestamp=datetime.now(),
            complainant="张三",
            content="等待时间太长，超过2小时",
            department="内科"
        )

        chains = [
            CausalityChain(
                level=0,
                effect="等待超过2小时",
                cause="医生资源不足",
                reasoning="由于患者流量大导致"
            )
        ]

        report = generator.generate(complaint, chains)

        assert report.complaint_id == "C001"
        assert report.complaint_content == "等待时间太长，超过2小时"
        assert len(report.causality_chains) == 1

    def test_generate_with_classified_causes(self):
        """测试生成带分类根因的报告"""
        generator = ReportGenerator()

        complaint = Complaint(
            id="C001",
            timestamp=datetime.now(),
            complainant="张三",
            content="等待时间太长",
            department="内科"
        )

        chain = CausalityChain(
            level=0,
            effect="等待超过2小时",
            cause="医生资源不足",
            reasoning="由于患者流量大导致"
        )

        subtype = RootCauseSubType(
            code="P002",
            name="就诊流程",
            category=RootCauseCategory.PROCESS,
            description="就诊环节存在问题"
        )
        classified = ClassifiedCause(
            chain=chain,
            category=RootCauseCategory.PROCESS,
            subtype=subtype,
            confidence=0.8,
            matched_keywords=["等待", "排队"]
        )

        report = generator.generate(
            complaint,
            [chain],
            classified_causes=[classified]
        )

        assert len(report.classified_causes) == 1
        assert "process" in report.category_distribution

    def test_generate_with_recommendations(self):
        """测试生成带建议的报告"""
        generator = ReportGenerator()

        complaint = Complaint(
            id="C001",
            timestamp=datetime.now(),
            complainant="张三",
            content="等待时间太长",
            department="内科"
        )

        chains = [
            CausalityChain(
                level=0,
                effect="等待超过2小时",
                cause="医生资源不足",
                reasoning="由于患者流量大导致"
            )
        ]

        recommendations = [
            Recommendation(
                category="process",
                priority=PriorityLevel.HIGH,
                suggestion="增加医生排班",
                reason="应对高峰时段"
            )
        ]

        report = generator.generate(
            complaint,
            chains,
            recommendations=recommendations
        )

        assert len(report.recommendations) == 1
        assert report.recommendations[0].suggestion == "增加医生排班"

    def test_render_text_builtin(self):
        """测试内置文本渲染"""
        generator = ReportGenerator()

        complaint = Complaint(
            id="C001",
            timestamp=datetime.now(),
            complainant="张三",
            content="等待时间太长",
            department="内科"
        )

        chains = [
            CausalityChain(
                level=0,
                effect="等待超过2小时",
                cause="医生资源不足",
                reasoning="由于患者流量大导致"
            )
        ]

        report = generator.generate(complaint, chains)
        text_output = generator.render(report, format="text")

        assert "C001" in text_output
        assert "等待时间太长" in text_output
        assert "因果链" in text_output

    def test_render_html_builtin(self):
        """测试内置HTML渲染"""
        generator = ReportGenerator()

        complaint = Complaint(
            id="C001",
            timestamp=datetime.now(),
            complainant="张三",
            content="等待时间太长",
            department="内科"
        )

        chains = [
            CausalityChain(
                level=0,
                effect="等待超过2小时",
                cause="医生资源不足",
                reasoning="由于患者流量大导致"
            )
        ]

        report = generator.generate(complaint, chains)
        html_output = generator.render(report, format="html")

        assert "<html" in html_output.lower() or "<!doctype" in html_output.lower()
        assert "C001" in html_output
        assert "等待时间太长" in html_output

    def test_render_nested_chains(self):
        """测试嵌套因果链渲染"""
        generator = ReportGenerator()

        complaint = Complaint(
            id="C001",
            timestamp=datetime.now(),
            complainant="张三",
            content="等待时间太长",
            department="内科"
        )

        # 创建嵌套因果链
        upstream_chain = CausalityChain(
            level=1,
            effect="医生资源不足",
            cause="排班不合理",
            reasoning="高峰时段人员配置不足"
        )
        chain = CausalityChain(
            level=0,
            effect="等待超过2小时",
            cause="医生资源不足",
            reasoning="由于患者流量大导致",
            upstream_chains=[upstream_chain]
        )

        report = generator.generate(complaint, [chain])
        text_output = generator.render(report, format="text")

        assert "等待超过2小时" in text_output
        assert "医生资源不足" in text_output
        assert "排班不合理" in text_output


class TestReportIntegration:
    """报告生成集成测试"""

    def test_full_report_flow(self):
        """测试完整报告生成流程"""
        generator = ReportGenerator()

        # 创建投诉
        complaint = Complaint(
            id="C001",
            timestamp=datetime.now(),
            complainant="张三",
            content="等了2小时才看到医生，医生态度还很冷淡",
            department="内科"
        )

        # 创建因果链
        chain = CausalityChain(
            level=0,
            effect="等了2小时，医生态度冷淡",
            cause="医生工作压力大",
            reasoning="患者多，医生少，导致时间紧张和服务态度问题",
            upstream_chains=[
                CausalityChain(
                    level=1,
                    effect="医生工作压力大",
                    cause="排班人员不足",
                    reasoning="未根据患者流量调整排班",
                    upstream_chains=[
                        CausalityChain(
                            level=2,
                            effect="排班人员不足",
                            cause="绩效管理侧重效率",
                            reasoning="绩效考核以量为导向，忽视服务质量"
                        )
                    ]
                )
            ]
        )

        # 创建分类根因
        subtype = RootCauseSubType(
            code="M008",
            name="绩效管理",
            category=RootCauseCategory.MANAGEMENT,
            description="绩效考核、激励制度不合理",
            keywords=["绩效", "考核", "激励"]
        )
        classified = ClassifiedCause(
            chain=chain,
            category=RootCauseCategory.MANAGEMENT,
            subtype=subtype,
            confidence=0.75,
            matched_keywords=["绩效", "考核"]
        )

        # 创建建议
        recommendations = [
            Recommendation(
                category="management",
                priority=PriorityLevel.HIGH,
                suggestion="调整绩效考核体系，增加服务质量权重",
                reason="当前考核过度侧重数量，导致服务质量下降"
            ),
            Recommendation(
                category="process",
                priority=PriorityLevel.MEDIUM,
                suggestion="优化就诊流程，设立分诊预检环节",
                reason="减少医生非必要工作量"
            )
        ]

        # 生成报告
        report = generator.generate(
            complaint,
            [chain],
            classified_causes=[classified],
            recommendations=recommendations
        )

        # 验证报告内容
        assert report.complaint_id == "C001"
        assert len(report.causality_chains) == 1
        assert len(report.classified_causes) == 1
        assert len(report.recommendations) == 2

        # 验证分类分布
        assert "management" in report.category_distribution

        # 验证摘要
        summary = report.get_summary()
        assert len(summary) > 0

        # 验证序列化
        report_dict = report.to_dict()
        assert report_dict["complaint_id"] == "C001"

        json_str = report.to_json()
        assert "C001" in json_str

        # 验证渲染输出
        text_output = generator.render(report, format="text")
        assert "投诉根因反向追溯报告" in text_output
        assert "C001" in text_output

        html_output = generator.render(report, format="html")
        assert "C001" in html_output
