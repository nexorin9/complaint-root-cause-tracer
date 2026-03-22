"""Markdown格式导出器"""

from pathlib import Path

from src.exporters.base_exporter import BaseExporter
from src.reporter import ReverseReport
from src.taxonomy import RootCauseCategory


class MarkdownExporter(BaseExporter):
    """Markdown格式报告导出器"""

    @property
    def file_extension(self) -> str:
        return "md"

    def export(self, reports: list[ReverseReport], output_path: str) -> None:
        """导出报告到Markdown文件

        Args:
            reports: 报告列表
            output_path: 输出文件路径
        """
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        md_content = self._generate_markdown(reports)

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(md_content)

    def export_single(self, report: ReverseReport) -> str:
        """导出单个报告为Markdown字符串

        Args:
            report: 报告对象

        Returns:
            Markdown格式字符串
        """
        return self._report_to_markdown(report)

    def export_batch(self, reports: list[ReverseReport], output_dir: str) -> list[str]:
        """批量导出报告，每个报告一个文件

        Args:
            reports: 报告列表
            output_dir: 输出目录

        Returns:
            生成的文件路径列表
        """
        output_path = Path(output_dir)
        output_path.mkdir(parents=True, exist_ok=True)

        file_paths = []
        for report in reports:
            # 生成安全的文件名
            safe_id = "".join(c if c.isalnum() else "_" for c in report.complaint_id)
            file_path = output_path / f"report_{safe_id}.md"
            self.export([report], str(file_path))
            file_paths.append(str(file_path))

        return file_paths

    def _generate_markdown(self, reports: list[ReverseReport]) -> str:
        """生成包含多个报告的Markdown文档

        Args:
            reports: 报告列表

        Returns:
            Markdown字符串
        """
        sections = [
            "# 投诉根因反向追溯报告汇总",
            "",
            f"**报告总数**: {len(reports)}",
            "",
            "---",
            ""
        ]

        for i, report in enumerate(reports, 1):
            sections.append(f"## 报告 #{i}: {report.complaint_id}")
            sections.append("")
            sections.append(self._report_to_markdown(report))
            sections.append("")
            sections.append("---")
            sections.append("")

        return "\n".join(sections)

    def _report_to_markdown(self, report: ReverseReport) -> str:
        """将单个报告转换为Markdown格式

        Args:
            report: 报告对象

        Returns:
            Markdown字符串
        """
        lines = [
            "### 投诉信息",
            "",
            f"- **投诉编号**: {report.complaint_id}",
            f"- **投诉人**: {report.complainant}",
            f"- **被投诉科室**: {report.department}",
            f"- **投诉时间**: {report.timestamp}",
            f"- **生成时间**: {report.created_at}",
            "",
            "### 投诉内容",
            "",
            f"> {report.complaint_content}",
            "",
            "### 报告摘要",
            "",
            f"{report.get_summary()}",
            ""
        ]

        # 类别分布
        if report.category_distribution:
            lines.append("### 根因分类分布")
            lines.append("")
            for cat_key, data in report.category_distribution.items():
                try:
                    cat_label = RootCauseCategory(cat_key).label
                except ValueError:
                    cat_label = cat_key
                lines.append(
                    f"- **{cat_label}**: {data['count']}条 ({data['percentage']}%)"
                )
            lines.append("")

        # 因果链
        if report.causality_chains:
            lines.append("### 因果链分析")
            lines.append("")
            for i, chain in enumerate(report.causality_chains, 1):
                lines.append(self._chain_to_markdown(chain, i))
            lines.append("")

        # 已分类根因
        if report.classified_causes:
            lines.append("### 根因分类")
            lines.append("")
            for cause in report.classified_causes:
                try:
                    cat_label = cause.category.label
                except AttributeError:
                    cat_label = cause.category.value if hasattr(cause.category, 'value') else str(cause.category)
                subtype_name = cause.subtype.name if cause.subtype else "未分类"
                lines.append(
                    f"- **[{cat_label} > {subtype_name}]** (置信度: {cause.confidence:.0%})"
                )
                lines.append(f"  - 根因: {cause.chain.cause}")
                lines.append(f"  - 表现: {cause.chain.effect}")
            lines.append("")

        # 处理建议
        if report.recommendations:
            lines.append("### 处理建议")
            lines.append("")
            priority_labels = {"high": "🔴 高", "medium": "🟡 中", "low": "⚪ 低"}
            for rec in report.recommendations:
                priority_label = priority_labels.get(rec.priority.value, rec.priority.value)
                lines.append(f"#### {priority_label}优先级")
                lines.append("")
                lines.append(f"**建议**: {rec.suggestion}")
                lines.append("")
                lines.append(f"**原因**: {rec.reason}")
                lines.append("")
                lines.append("---")
                lines.append("")

        return "\n".join(lines)

    def _chain_to_markdown(self, chain, index: int = 1, indent: int = 0) -> str:
        """将因果链转换为Markdown格式

        Args:
            chain: 因果链对象
            index: 链编号
            indent: 缩进级别

        Returns:
            Markdown字符串
        """
        prefix = "  " * indent
        lines = [
            f"{prefix}#### 因果链 #{index} (层级 {chain.level})",
            "",
            f"{prefix}- **表现**: {chain.effect}",
            f"{prefix}- **原因**: {chain.cause}"
        ]

        if chain.reasoning:
            lines.append(f"{prefix}- **推理**: {chain.reasoning}")

        if chain.upstream_chains:
            lines.append(f"{prefix}- **上游链**:")
            for i, upstream in enumerate(chain.upstream_chains, 1):
                lines.append(self._chain_to_markdown(upstream, i, indent + 1))

        return "\n".join(lines)
