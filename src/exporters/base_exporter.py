"""导出器基类"""

from abc import ABC, abstractmethod

from src.reporter import ReverseReport


class BaseExporter(ABC):
    """报告导出器基类"""

    @property
    @abstractmethod
    def file_extension(self) -> str:
        """返回文件扩展名（不含点）"""
        pass

    @abstractmethod
    def export(self, reports: list[ReverseReport], output_path: str) -> None:
        """导出报告到文件

        Args:
            reports: 报告列表
            output_path: 输出文件路径
        """
        pass

    @abstractmethod
    def export_single(self, report: ReverseReport) -> str:
        """导出单个报告为字符串

        Args:
            report: 报告对象

        Returns:
            导出的字符串内容
        """
        pass
