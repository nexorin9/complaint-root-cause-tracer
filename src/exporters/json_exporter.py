"""JSON格式导出器"""

import json
from pathlib import Path

from src.exporters.base_exporter import BaseExporter
from src.reporter import ReverseReport


class JSONExporter(BaseExporter):
    """JSON格式报告导出器"""

    @property
    def file_extension(self) -> str:
        return "json"

    def export(self, reports: list[ReverseReport], output_path: str) -> None:
        """导出报告到JSON文件

        Args:
            reports: 报告列表
            output_path: 输出文件路径
        """
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)

        data = {
            "total": len(reports),
            "reports": [report.to_dict() for report in reports]
        }

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def export_single(self, report: ReverseReport) -> str:
        """导出单个报告为JSON字符串

        Args:
            report: 报告对象

        Returns:
            JSON格式字符串
        """
        return json.dumps(report.to_dict(), ensure_ascii=False, indent=2)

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
            file_path = output_path / f"report_{report.complaint_id}.json"
            self.export([report], str(file_path))
            file_paths.append(str(file_path))

        return file_paths
