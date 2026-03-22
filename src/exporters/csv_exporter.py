"""CSV格式导出器"""

import csv
from pathlib import Path

from src.engine import AnalysisResult
from src.exporters.base_exporter import BaseExporter
from src.reporter import ReverseReport


class CSVExporter(BaseExporter):
    """CSV格式报告导出器"""

    @property
    def file_extension(self) -> str:
        return "csv"

    def export(self, reports: list[ReverseReport], output_path: str) -> None:
        """导出报告到CSV文件

        Args:
            reports: 报告列表
            output_path: 输出文件路径
        """
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        with open(output_path, "w", newline="", encoding="utf-8-sig") as f:
            writer = csv.writer(f)

            # 写入表头
            writer.writerow([
                "投诉编号",
                "投诉人",
                "科室",
                "投诉时间",
                "投诉内容",
                "报告摘要",
                "因果链数量",
                "分类根因数量",
                "建议数量",
                "主要根因类别",
                "高优先级建议数",
                "生成时间"
            ])

            # 写入数据行
            for report in reports:
                writer.writerow(self._report_to_row(report))

    def export_single(self, report: ReverseReport) -> str:
        """导出单个报告为CSV字符串

        Args:
            report: 报告对象

        Returns:
            CSV格式字符串
        """
        import io
        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow([
            "投诉编号",
            "投诉人",
            "科室",
            "投诉时间",
            "投诉内容",
            "报告摘要",
            "因果链数量",
            "分类根因数量",
            "建议数量",
            "主要根因类别",
            "高优先级建议数",
            "生成时间"
        ])

        writer.writerow(self._report_to_row(report))
        return output.getvalue()

    def _report_to_row(self, report: ReverseReport) -> list:
        """将报告转换为CSV行

        Args:
            report: 报告对象

        Returns:
            CSV行数据
        """
        # 统计因果链数量（递归）
        def count_chains(chains: list) -> int:
            count = len(chains)
            for chain in chains:
                count += count_chains(chain.upstream_chains)
            return count

        chain_count = count_chains(report.causality_chains)

        # 统计分类根因数量
        classified_count = len(report.classified_causes)

        # 统计建议数量
        rec_count = len(report.recommendations)

        # 主要根因类别
        if report.category_distribution:
            primary_cat = max(report.category_distribution.items(), key=lambda x: x[1]["count"])[0]
        else:
            primary_cat = ""

        # 高优先级建议数
        high_priority_count = sum(
            1 for r in report.recommendations if r.priority.value == "high"
        )

        return [
            report.complaint_id,
            report.complainant,
            report.department,
            report.timestamp,
            report.complaint_content[:100] + "..." if len(report.complaint_content) > 100 else report.complaint_content,
            report.get_summary(),
            chain_count,
            classified_count,
            rec_count,
            primary_cat,
            high_priority_count,
            report.created_at
        ]

    def export_results(self, results: list[AnalysisResult], output_path: str) -> None:
        """导出分析结果列表到CSV文件

        Args:
            results: 分析结果列表
            output_path: 输出文件路径
        """
        reports = [r.report for r in results if r.success and r.report]
        self.export(reports, output_path)
