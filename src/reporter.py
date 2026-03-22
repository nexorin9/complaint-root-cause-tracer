"""报告生成器模块 - 生成结构化反向报告"""

import json
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from src.classifier import ClassifiedCause, PriorityLevel
from src.models import Complaint
from src.reasoning import CausalityChain


@dataclass
class Recommendation:
    """处理建议

    属性:
        category: 所属根因类别
        priority: 优先级
        suggestion: 建议内容
        reason: 建议原因
    """
    category: str
    priority: PriorityLevel
    suggestion: str
    reason: str = ""

    def to_dict(self) -> dict:
        return {
            "category": self.category,
            "priority": self.priority.value,
            "suggestion": self.suggestion,
            "reason": self.reason
        }


@dataclass
class ReverseReport:
    """反向报告数据结构

    表示一条投诉的根因反向追溯报告。
    """
    complaint_id: str
    complaint_content: str
    department: str
    complainant: str
    timestamp: str
    causality_chains: list[CausalityChain] = field(default_factory=list)
    classified_causes: list[ClassifiedCause] = field(default_factory=list)
    recommendations: list[Recommendation] = field(default_factory=list)
    summary: str = ""
    category_distribution: dict[str, dict[str, Any]] = field(default_factory=dict)
    created_at: str = field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    def add_chain(self, chain: CausalityChain) -> None:
        """向报告中添加因果链

        Args:
            chain: 因果链对象
        """
        self.causality_chains.append(chain)

    def add_recommendation(self, recommendation: Recommendation) -> None:
        """向报告中添加处理建议

        Args:
            recommendation: 处理建议对象
        """
        self.recommendations.append(recommendation)

    def add_classified_cause(self, cause: ClassifiedCause) -> None:
        """向报告中添加已分类的根因

        Args:
            cause: 已分类的根因
        """
        self.classified_causes.append(cause)

    def get_summary(self) -> str:
        """生成报告摘要

        Returns:
            报告摘要文本
        """
        if self.summary:
            return self.summary

        chain_count = len(self.causality_chains)
        classified_count = len(self.classified_causes)

        # 统计各类别数量
        category_counts: dict[str, int] = {}
        for cause in self.classified_causes:
            cat = cause.category.value
            category_counts[cat] = category_counts.get(cat, 0) + 1

        # 找出主要根因
        primary_category = max(category_counts, key=lambda k: category_counts.get(k, 0)) if category_counts else None

        summary_parts = []
        summary_parts.append(f"本报告对投诉「{self.complaint_id}」进行了根因分析。")
        summary_parts.append(f"共发现 {chain_count} 条因果链，识别出 {classified_count} 个根因因素。")

        if primary_category:
            from src.taxonomy import RootCauseCategory
            cat_label = RootCauseCategory(primary_category).label if primary_category in [c.value for c in RootCauseCategory] else primary_category
            summary_parts.append(f"主要根因类型为「{cat_label}」。")

        high_priority = sum(1 for r in self.recommendations if r.priority == PriorityLevel.HIGH)
        if high_priority > 0:
            summary_parts.append(f"包含 {high_priority} 项高优先级处理建议。")

        self.summary = "".join(summary_parts)
        return self.summary

    def to_dict(self) -> dict:
        """转换为字典

        Returns:
            报告的字典表示
        """
        return {
            "complaint_id": self.complaint_id,
            "complaint_content": self.complaint_content,
            "department": self.department,
            "complainant": self.complainant,
            "timestamp": self.timestamp,
            "causality_chains": [c.to_dict() for c in self.causality_chains],
            "classified_causes": [c.to_dict() for c in self.classified_causes],
            "recommendations": [r.to_dict() for r in self.recommendations],
            "summary": self.get_summary(),
            "category_distribution": self.category_distribution,
            "created_at": self.created_at
        }

    def to_json(self) -> str:
        """序列化为JSON字符串

        Returns:
            JSON格式的报告字符串
        """
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)


class ReportGenerator:
    """报告生成器

    输入投诉内容和因果链，生成结构化反向报告。
    """

    def __init__(self):
        """初始化报告生成器"""
        pass

    def generate(
        self,
        complaint: Complaint,
        chains: list[CausalityChain],
        classified_causes: list[ClassifiedCause] | None = None,
        recommendations: list[Recommendation] | None = None
    ) -> ReverseReport:
        """生成反向报告

        Args:
            complaint: 投诉对象
            chains: 因果链列表
            classified_causes: 已分类的根因列表
            recommendations: 处理建议列表

        Returns:
            反向报告对象
        """
        report = ReverseReport(
            complaint_id=complaint.id,
            complaint_content=complaint.content,
            department=complaint.department,
            complainant=complaint.complainant,
            timestamp=complaint.timestamp.strftime("%Y-%m-%d %H:%M:%S") if isinstance(complaint.timestamp, datetime) else str(complaint.timestamp)
        )

        # 添加因果链
        for chain in chains:
            report.add_chain(chain)

        # 添加已分类的根因
        if classified_causes:
            for cause in classified_causes:
                report.add_classified_cause(cause)

            # 计算类别分布
            category_counts: dict[str, int] = {}
            for cause in classified_causes:
                cat = cause.category.value
                category_counts[cat] = category_counts.get(cat, 0) + 1

            total = len(classified_causes) if classified_causes else 1
            report.category_distribution = {
                k: {
                    "count": v,
                    "percentage": round(v / total * 100, 2)
                }
                for k, v in category_counts.items()
            }

        # 添加建议
        if recommendations:
            for rec in recommendations:
                report.add_recommendation(rec)

        return report

    def render(
        self,
        report: ReverseReport,
        template_name: str = "report_template.j2",
        format: str = "html"
    ) -> str:
        """渲染报告

        Args:
            report: 反向报告对象
            template_name: 模板文件名
            format: 输出格式（html/text）

        Returns:
            渲染后的报告文本
        """
        try:
            import os

            from jinja2 import Environment, FileSystemLoader, TemplateNotFound

            # 获取模板目录
            template_dir = os.path.join(os.path.dirname(__file__), "..", "templates")
            if not os.path.exists(template_dir):
                # 尝试当前目录
                template_dir = os.path.join(os.getcwd(), "templates")

            env = Environment(loader=FileSystemLoader(template_dir))

            # 注册自定义函数
            env.globals['render_chain'] = self._render_chain_jinja

            try:
                template = env.get_template(template_name)
            except TemplateNotFound:
                # 如果找不到模板，使用内置模板
                if format == "html":
                    return self._render_html_builtin(report)
                else:
                    return self._render_text_builtin(report)

            return template.render(report=report, format=format)

        except ImportError:
            # Jinja2未安装，使用内置渲染
            if format == "html":
                return self._render_html_builtin(report)
            else:
                return self._render_text_builtin(report)

    def _render_html_builtin(self, report: ReverseReport) -> str:
        """内置HTML渲染

        Args:
            report: 反向报告对象

        Returns:
            HTML格式的报告
        """
        from src.taxonomy import RootCauseCategory

        html_parts = [
            "<!DOCTYPE html>",
            "<html lang='zh-CN'>",
            "<head>",
            "<meta charset='UTF-8'>",
            "<meta name='viewport' content='width=device-width, initial-scale=1.0'>",
            "<title>投诉根因反向追溯报告</title>",
            "<style>",
            "body { font-family: 'Microsoft YaHei', Arial, sans-serif; max-width: 900px; margin: 0 auto; padding: 20px; line-height: 1.6; }",
            "h1 { color: #2c3e50; border-bottom: 3px solid #3498db; padding-bottom: 10px; }",
            "h2 { color: #34495e; margin-top: 30px; }",
            "h3 { color: #7f8c8d; }",
            ".info-box { background: #ecf0f1; padding: 15px; border-radius: 5px; margin: 20px 0; }",
            ".info-item { margin: 5px 0; }",
            ".label { font-weight: bold; color: #2980b9; }",
            ".chain { background: #f9f9f9; border-left: 4px solid #3498db; padding: 15px; margin: 15px 0; }",
            ".chain-level { color: #e74c3c; font-weight: bold; }",
            ".cause-box { background: #fef9e7; border-left: 4px solid #f39c12; padding: 10px; margin: 10px 0; }",
            ".recommendation { background: #e8f8f5; border-left: 4px solid #1abc9c; padding: 10px; margin: 10px 0; }",
            ".priority-high { color: #e74c3c; font-weight: bold; }",
            ".priority-medium { color: #f39c12; font-weight: bold; }",
            ".priority-low { color: #95a5a6; }",
            ".summary { background: #ebdef0; padding: 15px; border-radius: 5px; margin: 20px 0; }",
            ".category-dist { display: flex; gap: 10px; flex-wrap: wrap; margin: 10px 0; }",
            ".category-tag { background: #3498db; color: white; padding: 5px 10px; border-radius: 15px; font-size: 12px; }",
            "</style>",
            "</head>",
            "<body>",
            "<h1>投诉根因反向追溯报告</h1>",

            "<div class='info-box'>",
            "<div class='info-item'><span class='label'>投诉编号：</span>" + report.complaint_id + "</div>",
            "<div class='info-item'><span class='label'>投诉人：</span>" + report.complainant + "</div>",
            "<div class='info-item'><span class='label'>被投诉科室：</span>" + report.department + "</div>",
            "<div class='info-item'><span class='label'>投诉时间：</span>" + report.timestamp + "</div>",
            "<div class='info-item'><span class='label'>生成时间：</span>" + report.created_at + "</div>",
            "</div>",

            "<h2>投诉内容</h2>",
            "<div class='info-box'>" + report.complaint_content + "</div>",

            "<h2>报告摘要</h2>",
            "<div class='summary'>" + report.get_summary() + "</div>"
        ]

        # 类别分布
        if report.category_distribution:
            html_parts.append("<h2>根因分类分布</h2>")
            html_parts.append("<div class='category-dist'>")
            for cat_key, data in report.category_distribution.items():
                try:
                    cat_label = RootCauseCategory(cat_key).label
                except ValueError:
                    cat_label = cat_key
                html_parts.append(
                    f"<span class='category-tag'>{cat_label}: {data['count']}条 ({data['percentage']}%)</span>"
                )
            html_parts.append("</div>")

        # 因果链
        if report.causality_chains:
            html_parts.append("<h2>因果链分析</h2>")
            for i, chain in enumerate(report.causality_chains, 1):
                html_parts.append(self._render_chain_html(chain, i))

        # 已分类根因
        if report.classified_causes:
            html_parts.append("<h2>根因分类</h2>")
            for cause in report.classified_causes:
                try:
                    cat_label = cause.category.label
                except AttributeError:
                    cat_label = cause.category.value if hasattr(cause.category, 'value') else str(cause.category)
                subtype_name = cause.subtype.name if cause.subtype else "未分类"
                html_parts.append(
                    f"<div class='cause-box'>"
                    f"<strong>类别：</strong>{cat_label} &gt; {subtype_name} "
                    f"<span class='priority-medium'>(置信度: {cause.confidence:.0%})</span><br>"
                    f"<strong>根因：</strong>{cause.chain.cause}<br>"
                    f"<strong>表现：</strong>{cause.chain.effect}"
                    f"</div>"
                )

        # 处理建议
        if report.recommendations:
            html_parts.append("<h2>处理建议</h2>")
            for rec in report.recommendations:
                priority_class = f"priority-{rec.priority.value}"
                priority_label = {"high": "高", "medium": "中", "low": "低"}.get(rec.priority.value, rec.priority.value)
                html_parts.append(
                    f"<div class='recommendation'>"
                    f"<span class='{priority_class}'>[{priority_label}优先级]</span> "
                    f"<strong>{rec.suggestion}</strong><br>"
                    f"<span class='label'>原因：</span>{rec.reason}"
                    f"</div>"
                )

        html_parts.extend([
            "</body>",
            "</html>"
        ])

        return "\n".join(html_parts)

    def _render_chain_html(self, chain: CausalityChain, index: int = 1) -> str:
        """渲染单条因果链为HTML

        Args:
            chain: 因果链对象
            index: 链编号

        Returns:
            HTML片段
        """
        parts = [
            "<div class='chain'>",
            f"<h3>因果链 #{index} <span class='chain-level'>(层级 {chain.level})</span></h3>",
            f"<div><strong>表现：</strong>{chain.effect}</div>",
            f"<div class='cause-box'><strong>原因：</strong>{chain.cause}</div>"
        ]

        if chain.reasoning:
            parts.append(f"<div><em>推理：{chain.reasoning}</em></div>")

        # 递归渲染上游链
        if chain.upstream_chains:
            parts.append("<div style='margin-left: 20px;'>")
            for i, upstream in enumerate(chain.upstream_chains, 1):
                parts.append(self._render_chain_html(upstream, i))
            parts.append("</div>")

        parts.append("</div>")
        return "\n".join(parts)

    def _render_text_builtin(self, report: ReverseReport) -> str:
        """内置文本渲染

        Args:
            report: 反向报告对象

        Returns:
            文本格式的报告
        """
        from src.taxonomy import RootCauseCategory

        lines = [
            "=" * 60,
            "投诉根因反向追溯报告",
            "=" * 60,
            "",
            "【投诉信息】",
            f"投诉编号: {report.complaint_id}",
            f"投诉人: {report.complainant}",
            f"被投诉科室: {report.department}",
            f"投诉时间: {report.timestamp}",
            f"生成时间: {report.created_at}",
            "",
            "【投诉内容】",
            report.complaint_content,
            "",
            "【报告摘要】",
            report.get_summary(),
            ""
        ]

        # 类别分布
        if report.category_distribution:
            lines.append("【根因分类分布】")
            for cat_key, data in report.category_distribution.items():
                try:
                    cat_label = RootCauseCategory(cat_key).label
                except ValueError:
                    cat_label = cat_key
                lines.append(f"  - {cat_label}: {data['count']}条 ({data['percentage']}%)")
            lines.append("")

        # 因果链
        if report.causality_chains:
            lines.append("【因果链分析】")
            for i, chain in enumerate(report.causality_chains, 1):
                lines.append(self._render_chain_text(chain, i))
            lines.append("")

        # 已分类根因
        if report.classified_causes:
            lines.append("【根因分类】")
            for cause in report.classified_causes:
                try:
                    cat_label = cause.category.label
                except AttributeError:
                    cat_label = cause.category.value if hasattr(cause.category, 'value') else str(cause.category)
                subtype_name = cause.subtype.name if cause.subtype else "未分类"
                lines.append(
                    f"  [{cat_label} > {subtype_name}] (置信度: {cause.confidence:.0%})\n"
                    f"    根因: {cause.chain.cause}\n"
                    f"    表现: {cause.chain.effect}"
                )
            lines.append("")

        # 处理建议
        if report.recommendations:
            lines.append("【处理建议】")
            priority_labels = {"high": "高", "medium": "中", "low": "低"}
            for rec in report.recommendations:
                priority_label = priority_labels.get(rec.priority.value, rec.priority.value)
                lines.append(
                    f"  [{priority_label}优先级] {rec.suggestion}\n"
                    f"    原因: {rec.reason}"
                )
            lines.append("")

        lines.append("=" * 60)
        return "\n".join(lines)

    def _render_chain_text(self, chain: CausalityChain, index: int = 1, indent: int = 0) -> str:
        """渲染单条因果链为文本

        Args:
            chain: 因果链对象
            index: 链编号
            indent: 缩进级别

        Returns:
            文本片段
        """
        prefix = "  " * indent
        lines = [
            f"{prefix}因果链 #{index} (层级 {chain.level}):",
            f"{prefix}  表现: {chain.effect}",
            f"{prefix}  原因: {chain.cause}"
        ]

        if chain.reasoning:
            lines.append(f"{prefix}  推理: {chain.reasoning}")

        # 递归渲染上游链
        if chain.upstream_chains:
            for i, upstream in enumerate(chain.upstream_chains, 1):
                lines.append(self._render_chain_text(upstream, i, indent + 1))

        return "\n".join(lines)

    def _render_chain_jinja(self, chain: CausalityChain, index: int = 1) -> str:
        """渲染单条因果链为HTML（用于Jinja2模板）

        Args:
            chain: 因果链对象
            index: 链编号

        Returns:
            HTML片段
        """
        lines = [
            '<div class="chain">',
            f'<h3>因果链 #{index} <span class="chain-level">(层级 {chain.level})</span></h3>',
            f'<div class="effect-box"><strong>表现：</strong>{chain.effect}</div>',
            f'<div class="cause-box"><strong>原因：</strong>{chain.cause}</div>'
        ]

        if chain.reasoning:
            lines.append(f'<div class="reasoning"><em>推理：{chain.reasoning}</em></div>')

        # 递归渲染上游链
        if chain.upstream_chains:
            lines.append('<div class="chain-nested">')
            for i, upstream in enumerate(chain.upstream_chains, 1):
                lines.append(self._render_chain_jinja(upstream, i))
            lines.append('</div>')

        lines.append('</div>')
        return '\n'.join(lines)
