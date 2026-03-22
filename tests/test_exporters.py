"""报告导出器单元测试"""

import os
import pytest
import tempfile
from pathlib import Path
from datetime import datetime
from unittest.mock import MagicMock, patch

from src.models import Complaint
from src.reasoning import CausalityChain
from src.classifier import ClassifiedCause, PriorityLevel
from src.taxonomy import RootCauseCategory, RootCauseSubType
from src.reporter import Recommendation, ReverseReport, ReportGenerator
from src.engine import AnalysisResult

from src.exporters import (
    BaseExporter,
    CSVExporter,
    JSONExporter,
    HTMLExporter,
    MarkdownExporter,
    ExporterFactory
)


class TestCSVExporter:
    """CSV导出器测试"""

    def setup_method(self):
        """创建测试用报告"""
        self.report = self._create_test_report()

    def _create_test_report(self) -> ReverseReport:
        """创建测试用报告"""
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
            suggestion="增加医生排班",
            reason="应对高峰时段"
        )
        report.add_recommendation(rec)

        return report

    def test_file_extension(self):
        """测试文件扩展名"""
        exporter = CSVExporter()
        assert exporter.file_extension == "csv"

    def test_export_single(self):
        """测试导出单个报告为字符串"""
        exporter = CSVExporter()
        result = exporter.export_single(self.report)

        assert "C001" in result
        assert "张三" in result
        assert "内科" in result

    def test_export_to_file(self):
        """测试导出到文件"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, "report.csv")
            exporter = CSVExporter()
            exporter.export([self.report], output_path)

            assert os.path.exists(output_path)

            with open(output_path, "r", encoding="utf-8-sig") as f:
                content = f.read()
                assert "C001" in content
                assert "内科" in content

    def test_export_batch(self):
        """测试批量导出"""
        report2 = self._create_test_report()
        report2.complaint_id = "C002"

        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, "reports.csv")
            exporter = CSVExporter()
            exporter.export([self.report, report2], output_path)

            assert os.path.exists(output_path)

            with open(output_path, "r", encoding="utf-8-sig") as f:
                content = f.read()
                assert "C001" in content
                assert "C002" in content


class TestJSONExporter:
    """JSON导出器测试"""

    def setup_method(self):
        """创建测试用报告"""
        self.report = self._create_test_report()

    def _create_test_report(self) -> ReverseReport:
        """创建测试用报告"""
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
        return report

    def test_file_extension(self):
        """测试文件扩展名"""
        exporter = JSONExporter()
        assert exporter.file_extension == "json"

    def test_export_single(self):
        """测试导出单个报告为字符串"""
        exporter = JSONExporter()
        result = exporter.export_single(self.report)

        assert "C001" in result
        assert "等待时间太长" in result
        assert "causality_chains" in result

    def test_export_to_file(self):
        """测试导出到文件"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, "report.json")
            exporter = JSONExporter()
            exporter.export([self.report], output_path)

            assert os.path.exists(output_path)

            import json
            with open(output_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                assert data["total"] == 1
                assert data["reports"][0]["complaint_id"] == "C001"

    def test_export_batch_to_files(self):
        """测试批量导出为多个文件"""
        report2 = self._create_test_report()
        report2.complaint_id = "C002"

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = JSONExporter()
            file_paths = exporter.export_batch([self.report, report2], tmpdir)

            assert len(file_paths) == 2
            assert all(os.path.exists(p) for p in file_paths)


class TestHTMLExporter:
    """HTML导出器测试"""

    def setup_method(self):
        """创建测试用报告"""
        self.report = self._create_test_report()

    def _create_test_report(self) -> ReverseReport:
        """创建测试用报告"""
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
        return report

    def test_file_extension(self):
        """测试文件扩展名"""
        exporter = HTMLExporter()
        assert exporter.file_extension == "html"

    def test_export_single(self):
        """测试导出单个报告为HTML字符串"""
        exporter = HTMLExporter()
        result = exporter.export_single(self.report)

        assert "<" in result
        assert "C001" in result
        assert "等待时间太长" in result

    def test_export_to_file(self):
        """测试导出到文件"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, "report.html")
            exporter = HTMLExporter()
            exporter.export([self.report], output_path)

            assert os.path.exists(output_path)

            with open(output_path, "r", encoding="utf-8") as f:
                content = f.read()
                assert "<html" in content.lower() or "<!doctype" in content.lower()
                assert "C001" in content


class TestMarkdownExporter:
    """Markdown导出器测试"""

    def setup_method(self):
        """创建测试用报告"""
        self.report = self._create_test_report()

    def _create_test_report(self) -> ReverseReport:
        """创建测试用报告"""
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
            suggestion="增加医生排班",
            reason="应对高峰时段"
        )
        report.add_recommendation(rec)

        return report

    def test_file_extension(self):
        """测试文件扩展名"""
        exporter = MarkdownExporter()
        assert exporter.file_extension == "md"

    def test_export_single(self):
        """测试导出单个报告为Markdown字符串"""
        exporter = MarkdownExporter()
        result = exporter.export_single(self.report)

        assert "#" in result  # Markdown标题
        assert "C001" in result
        assert "等待时间太长" in result

    def test_export_to_file(self):
        """测试导出到文件"""
        with tempfile.TemporaryDirectory() as tmpdir:
            output_path = os.path.join(tmpdir, "report.md")
            exporter = MarkdownExporter()
            exporter.export([self.report], output_path)

            assert os.path.exists(output_path)

            with open(output_path, "r", encoding="utf-8") as f:
                content = f.read()
                assert "#" in content
                assert "C001" in content

    def test_export_batch_to_files(self):
        """测试批量导出为多个文件"""
        report2 = self._create_test_report()
        report2.complaint_id = "C002"

        with tempfile.TemporaryDirectory() as tmpdir:
            exporter = MarkdownExporter()
            file_paths = exporter.export_batch([self.report, report2], tmpdir)

            assert len(file_paths) == 2
            assert all(os.path.exists(p) for p in file_paths)


class TestExporterFactory:
    """导出器工厂测试"""

    def test_get_csv_exporter(self):
        """测试获取CSV导出器"""
        exporter = ExporterFactory.get_exporter("csv")
        assert isinstance(exporter, CSVExporter)

    def test_get_json_exporter(self):
        """测试获取JSON导出器"""
        exporter = ExporterFactory.get_exporter("json")
        assert isinstance(exporter, JSONExporter)

    def test_get_html_exporter(self):
        """测试获取HTML导出器"""
        exporter = ExporterFactory.get_exporter("html")
        assert isinstance(exporter, HTMLExporter)

    def test_get_markdown_exporter(self):
        """测试获取Markdown导出器"""
        exporter = ExporterFactory.get_exporter("md")
        assert isinstance(exporter, MarkdownExporter)

        exporter2 = ExporterFactory.get_exporter("markdown")
        assert isinstance(exporter2, MarkdownExporter)

    def test_get_exporter_case_insensitive(self):
        """测试大小写不敏感"""
        exporter1 = ExporterFactory.get_exporter("CSV")
        exporter2 = ExporterFactory.get_exporter("Json")
        exporter3 = ExporterFactory.get_exporter("HTML")

        assert isinstance(exporter1, CSVExporter)
        assert isinstance(exporter2, JSONExporter)
        assert isinstance(exporter3, HTMLExporter)

    def test_get_exporter_unsupported_format(self):
        """测试不支持的格式"""
        with pytest.raises(ValueError) as exc_info:
            ExporterFactory.get_exporter("xml")

        assert "不支持" in str(exc_info.value)

    def test_get_exporter_by_extension(self):
        """测试根据扩展名获取导出器"""
        exporter = ExporterFactory.get_exporter_by_extension("report.csv")
        assert isinstance(exporter, CSVExporter)

        exporter = ExporterFactory.get_exporter_by_extension("report.json")
        assert isinstance(exporter, JSONExporter)

        exporter = ExporterFactory.get_exporter_by_extension("/path/to/report.html")
        assert isinstance(exporter, HTMLExporter)

        exporter = ExporterFactory.get_exporter_by_extension("report.unknown")
        assert exporter is None

    def test_supported_formats(self):
        """测试支持的格式列表"""
        formats = ExporterFactory.supported_formats()
        assert "csv" in formats
        assert "json" in formats
        assert "html" in formats
        assert "md" in formats
        assert "markdown" in formats

    def test_register_exporter(self):
        """测试注册新的导出器"""
        class CustomExporter(BaseExporter):
            @property
            def file_extension(self):
                return "custom"

            def export(self, reports, output_path):
                pass

            def export_single(self, report):
                return "custom"

        ExporterFactory.register_exporter("custom", CustomExporter)

        exporter = ExporterFactory.get_exporter("custom")
        assert isinstance(exporter, CustomExporter)
        assert exporter.file_extension == "custom"


class TestExportIntegration:
    """导出器集成测试"""

    def test_all_exporters_produce_output(self):
        """测试所有导出器都能产生输出"""
        report = ReverseReport(
            complaint_id="C001",
            complaint_content="测试投诉内容",
            department="测试科室",
            complainant="测试人",
            timestamp="2024-01-01 10:00:00"
        )

        chain = CausalityChain(
            level=0,
            effect="测试表现",
            cause="测试原因",
            reasoning="测试推理"
        )
        report.add_chain(chain)

        exporters = [
            CSVExporter(),
            JSONExporter(),
            HTMLExporter(),
            MarkdownExporter()
        ]

        for exporter in exporters:
            result = exporter.export_single(report)
            assert result is not None
            assert len(result) > 0
            assert "C001" in result

    def test_export_preserves_data_integrity(self):
        """测试导出保持数据完整性"""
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

        rec = Recommendation(
            category="process",
            priority=PriorityLevel.HIGH,
            suggestion="增加医生排班",
            reason="应对高峰时段"
        )
        report.add_recommendation(rec)

        # 测试各个导出器
        csv_exporter = CSVExporter()
        json_exporter = JSONExporter()

        csv_result = csv_exporter.export_single(report)
        json_result = json_exporter.export_single(report)

        # CSV应该包含关键信息
        assert "C001" in csv_result
        assert "内科" in csv_result

        # JSON应该包含所有字段
        import json
        json_data = json.loads(json_result)
        assert json_data["complaint_id"] == "C001"
        assert json_data["department"] == "内科"
        assert len(json_data["causality_chains"]) == 1
        assert len(json_data["recommendations"]) == 1
