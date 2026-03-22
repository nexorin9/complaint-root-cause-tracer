"""HTML格式导出器"""

from pathlib import Path
from typing import cast

from src.exporters.base_exporter import BaseExporter
from src.reporter import ReportGenerator, ReverseReport


class HTMLExporter(BaseExporter):
    """HTML格式报告导出器"""

    def __init__(self):
        self.report_generator = ReportGenerator()

    @property
    def file_extension(self) -> str:
        return "html"

    def export(self, reports: list[ReverseReport], output_path: str) -> None:
        """导出报告到HTML文件

        Args:
            reports: 报告列表
            output_path: 输出文件路径
        """
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        html_content = self._generate_html(reports)

        with open(output_path, "w", encoding="utf-8") as f:
            f.write(html_content)

    def export_single(self, report: ReverseReport) -> str:
        """导出单个报告为HTML字符串

        Args:
            report: 报告对象

        Returns:
            HTML格式字符串
        """
        return cast(str, self.report_generator.render(report, format="html"))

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
            file_path = output_path / f"report_{report.complaint_id}.html"
            self.export([report], str(file_path))
            file_paths.append(str(file_path))

        return file_paths

    def _generate_html(self, reports: list[ReverseReport]) -> str:
        """生成包含多个报告的HTML页面

        Args:
            reports: 报告列表

        Returns:
            HTML字符串
        """

        report_sections = []
        for i, report in enumerate(reports, 1):
            sections = [
                f"<div class='report' id='report-{i}'>",
                f"<h2>报告 #{i}: {report.complaint_id}</h2>",
                self._render_report_summary(report),
                "</div>"
            ]
            report_sections.append("\n".join(sections))

        html_template = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>投诉根因分析报告汇总</title>
    <style>
        body {{
            font-family: 'Microsoft YaHei', Arial, sans-serif;
            max-width: 1200px;
            margin: 0 auto;
            padding: 20px;
            line-height: 1.6;
            background-color: #f5f5f5;
        }}
        h1 {{
            color: #2c3e50;
            border-bottom: 3px solid #3498db;
            padding-bottom: 10px;
            text-align: center;
        }}
        .report {{
            background: white;
            border-radius: 8px;
            padding: 20px;
            margin: 20px 0;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }}
        h2 {{
            color: #34495e;
            margin-top: 0;
            border-bottom: 2px solid #ecf0f1;
            padding-bottom: 10px;
        }}
        .info-box {{
            background: #ecf0f1;
            padding: 15px;
            border-radius: 5px;
            margin: 15px 0;
        }}
        .info-item {{
            margin: 5px 0;
        }}
        .label {{
            font-weight: bold;
            color: #2980b9;
        }}
        .chain {{
            background: #f9f9f9;
            border-left: 4px solid #3498db;
            padding: 15px;
            margin: 15px 0;
        }}
        .cause-box {{
            background: #fef9e7;
            border-left: 4px solid #f39c12;
            padding: 10px;
            margin: 10px 0;
        }}
        .recommendation {{
            background: #e8f8f5;
            border-left: 4px solid #1abc9c;
            padding: 10px;
            margin: 10px 0;
        }}
        .priority-high {{
            color: #e74c3c;
            font-weight: bold;
        }}
        .priority-medium {{
            color: #f39c12;
            font-weight: bold;
        }}
        .priority-low {{
            color: #95a5a6;
        }}
        .summary {{
            background: #ebdef0;
            padding: 15px;
            border-radius: 5px;
            margin: 20px 0;
        }}
        .category-tag {{
            background: #3498db;
            color: white;
            padding: 5px 10px;
            border-radius: 15px;
            font-size: 12px;
            display: inline-block;
            margin: 5px;
        }}
        .toc {{
            background: #2c3e50;
            color: white;
            padding: 20px;
            border-radius: 8px;
            margin: 20px 0;
        }}
        .toc ul {{
            list-style: none;
            padding: 0;
        }}
        .toc li {{
            padding: 5px 0;
        }}
        .toc a {{
            color: #3498db;
            text-decoration: none;
        }}
        .toc a:hover {{
            text-decoration: underline;
        }}
    </style>
</head>
<body>
    <h1>投诉根因反向追溯报告汇总</h1>

    <div class="toc">
        <h3>报告目录</h3>
        <ul>
            {"".join(f'<li><a href="#report-{i}">{i}. {report.complaint_id} - {report.department}</a></li>' for i, report in enumerate(reports, 1))}
        </ul>
    </div>

    {"".join(report_sections)}

    <div style="text-align: center; margin: 40px 0; color: #7f8c8d;">
        <p>共 {len(reports)} 份报告 | 生成时间: {reports[0].created_at if reports else "N/A"}</p>
    </div>
</body>
</html>"""

        return html_template

    def _render_report_summary(self, report: ReverseReport) -> str:
        """渲染单个报告摘要

        Args:
            report: 报告对象

        Returns:
            HTML片段
        """
        from src.taxonomy import RootCauseCategory

        parts = [
            "<div class='info-box'>",
            f"<div class='info-item'><span class='label'>投诉编号：</span>{report.complaint_id}</div>",
            f"<div class='info-item'><span class='label'>投诉人：</span>{report.complainant}</div>",
            f"<div class='info-item'><span class='label'>被投诉科室：</span>{report.department}</div>",
            f"<div class='info-item'><span class='label'>投诉时间：</span>{report.timestamp}</div>",
            "</div>",
            f"<div class='summary'><strong>摘要：</strong>{report.get_summary()}</div>"
        ]

        # 类别分布
        if report.category_distribution:
            parts.append("<div>")
            for cat_key, data in report.category_distribution.items():
                try:
                    cat_label = RootCauseCategory(cat_key).label
                except ValueError:
                    cat_label = cat_key
                parts.append(
                    f"<span class='category-tag'>{cat_label}: {data['count']}条 ({data['percentage']}%)</span>"
                )
            parts.append("</div>")

        # 因果链
        if report.causality_chains:
            parts.append("<h3>因果链分析</h3>")
            for i, chain in enumerate(report.causality_chains, 1):
                parts.append(self._render_chain_html(chain, i))

        # 处理建议
        if report.recommendations:
            parts.append("<h3>处理建议</h3>")
            for rec in report.recommendations:
                priority_class = f"priority-{rec.priority.value}"
                priority_label = {"high": "高", "medium": "中", "low": "低"}.get(rec.priority.value, rec.priority.value)
                parts.append(
                    f"<div class='recommendation'>"
                    f"<span class='{priority_class}'>[{priority_label}优先级]</span> "
                    f"<strong>{rec.suggestion}</strong><br>"
                    f"<span class='label'>原因：</span>{rec.reason}"
                    f"</div>"
                )

        return "\n".join(parts)

    def _render_chain_html(self, chain, index: int = 1, indent: int = 0) -> str:
        """渲染单条因果链为HTML

        Args:
            chain: 因果链对象
            index: 链编号
            indent: 缩进级别

        Returns:
            HTML片段
        """
        prefix = "&nbsp;" * (indent * 4)
        parts = [
            f"{prefix}<div class='chain'>",
            f"{prefix}<strong>因果链 #{index} (层级 {chain.level}):</strong><br>",
            f"{prefix}&nbsp;&nbsp;表现: {chain.effect}<br>",
            f"{prefix}&nbsp;&nbsp;原因: {chain.cause}"
        ]

        if chain.reasoning:
            parts.append(f"{prefix}&nbsp;&nbsp;推理: {chain.reasoning}")

        if chain.upstream_chains:
            for i, upstream in enumerate(chain.upstream_chains, 1):
                parts.append(self._render_chain_html(upstream, i, indent + 1))

        parts.append(f"{prefix}</div>")
        return "<br>".join(parts)
