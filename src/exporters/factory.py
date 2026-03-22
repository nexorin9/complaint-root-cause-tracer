"""导出器工厂类"""


from src.exporters.base_exporter import BaseExporter
from src.exporters.csv_exporter import CSVExporter
from src.exporters.html_exporter import HTMLExporter
from src.exporters.json_exporter import JSONExporter
from src.exporters.markdown_exporter import MarkdownExporter


class ExporterFactory:
    """报告导出器工厂类"""

    _exporters: dict[str, type[BaseExporter]] = {
        "csv": CSVExporter,
        "json": JSONExporter,
        "html": HTMLExporter,
        "md": MarkdownExporter,
        "markdown": MarkdownExporter,
    }

    @classmethod
    def get_exporter(cls, format: str) -> BaseExporter:
        """根据格式获取导出器

        Args:
            format: 文件格式（csv/json/html/md/markdown）

        Returns:
            对应的导出器实例

        Raises:
            ValueError: 不支持的格式
        """
        format_lower = format.lower().strip()

        if format_lower not in cls._exporters:
            supported = ", ".join(cls._exporters.keys())
            raise ValueError(
                f"不支持的导出格式: {format}。支持的格式: {supported}"
            )

        return cls._exporters[format_lower]()

    @classmethod
    def get_exporter_by_extension(cls, filename: str) -> BaseExporter | None:
        """根据文件名获取导出器

        Args:
            filename: 文件名或路径

        Returns:
            对应的导出器实例，如果不支持则返回None
        """
        import os
        ext = os.path.splitext(filename)[1].lower().lstrip(".")

        if not ext or ext not in cls._exporters:
            return None

        return cls._exporters[ext]()

    @classmethod
    def register_exporter(cls, format: str, exporter_class: type[BaseExporter]) -> None:
        """注册新的导出器

        Args:
            format: 文件格式
            exporter_class: 导出器类
        """
        cls._exporters[format.lower()] = exporter_class

    @classmethod
    def supported_formats(cls) -> list:
        """获取支持的格式列表

        Returns:
            支持的格式列表
        """
        return list(cls._exporters.keys())
