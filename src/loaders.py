"""数据加载器模块 - 支持CSV/Excel格式的投诉数据加载"""

import csv
from abc import ABC, abstractmethod
from collections.abc import Iterator
from pathlib import Path

import pandas as pd

from .models import Complaint


class BaseLoader(ABC):
    """数据加载器基类"""

    @abstractmethod
    def load(self, file_path: str) -> list[Complaint]:
        """加载投诉数据

        Args:
            file_path: 文件路径

        Returns:
            Complaint 列表
        """
        pass

    @abstractmethod
    def iter_load(self, file_path: str) -> Iterator[Complaint]:
        """迭代加载投诉数据（适用于大文件）

        Args:
            file_path: 文件路径

        Yields:
            Complaint 对象
        """
        pass


class CSVLoader(BaseLoader):
    """CSV格式投诉数据加载器"""

    def __init__(self, encoding: str = "utf-8"):
        """初始化CSV加载器

        Args:
            encoding: 文件编码，默认utf-8
        """
        self.encoding = encoding

    def load(self, file_path: str) -> list[Complaint]:
        """加载CSV文件中的所有投诉数据

        Args:
            file_path: CSV文件路径

        Returns:
            Complaint 列表
        """
        return list(self.iter_load(file_path))

    def iter_load(self, file_path: str) -> Iterator[Complaint]:
        """迭代加载CSV文件中的投诉数据

        Args:
            file_path: CSV文件路径

        Yields:
            Complaint 对象
        """
        # 尝试不同编码读取文件
        for encoding in [self.encoding, "utf-8", "gbk", "gb2312"]:
            try:
                with open(file_path, encoding=encoding) as f:
                    reader = csv.DictReader(f)
                    for row in reader:
                        try:
                            yield Complaint.from_dict(row)
                        except Exception:
                            # 跳过解析失败的行
                            continue
                break
            except UnicodeDecodeError:
                continue


class ExcelLoader(BaseLoader):
    """Excel格式投诉数据加载器"""

    def __init__(self, sheet_name: str | int = 0):
        """初始化Excel加载器

        Args:
            sheet_name: 工作表名称或索引，默认第一个
        """
        self.sheet_name = sheet_name

    def load(self, file_path: str) -> list[Complaint]:
        """加载Excel文件中的所有投诉数据

        Args:
            file_path: Excel文件路径

        Returns:
            Complaint 列表
        """
        return list(self.iter_load(file_path))

    def iter_load(self, file_path: str) -> Iterator[Complaint]:
        """迭代加载Excel文件中的投诉数据

        Args:
            file_path: Excel文件路径

        Yields:
            Complaint 对象
        """
        df = pd.read_excel(file_path, sheet_name=self.sheet_name)
        for _, row in df.iterrows():
            try:
                # 将pandas Series转换为字典
                data = row.to_dict()
                yield Complaint.from_dict(data)
            except Exception:
                # 跳过解析失败的行
                continue


class DataSourceFactory:
    """数据源工厂类：根据文件扩展名返回对应加载器"""

    _LOADERS: dict[str, type[BaseLoader]] = {
        ".csv": CSVLoader,
        ".xlsx": ExcelLoader,
        ".xls": ExcelLoader,
    }

    @classmethod
    def get_loader(cls, file_path: str, **kwargs) -> BaseLoader:
        """根据文件扩展名获取对应的加载器

        Args:
            file_path: 文件路径
            **kwargs: 传递给加载器的额外参数

        Returns:
            对应的加载器实例

        Raises:
            ValueError: 不支持的文件类型
        """
        ext = Path(file_path).suffix.lower()
        loader_class = cls._LOADERS.get(ext)
        if loader_class is None:
            supported = ", ".join(cls._LOADERS.keys())
            raise ValueError(f"不支持的文件类型: {ext}，支持的类型: {supported}")
        return loader_class(**kwargs)

    @classmethod
    def load(cls, file_path: str, **kwargs) -> list[Complaint]:
        """直接加载文件（便捷方法）

        Args:
            file_path: 文件路径
            **kwargs: 传递给加载器的额外参数

        Returns:
            Complaint 列表
        """
        loader = cls.get_loader(file_path, **kwargs)
        return loader.load(file_path)

    @classmethod
    def iter_load(cls, file_path: str, **kwargs) -> Iterator[Complaint]:
        """迭代加载文件（便捷方法）

        Args:
            file_path: 文件路径
            **kwargs: 传递给加载器的额外参数

        Yields:
            Complaint 对象
        """
        loader = cls.get_loader(file_path, **kwargs)
        yield from loader.iter_load(file_path)

    @classmethod
    def supported_extensions(cls) -> list[str]:
        """获取支持的文件扩展名

        Returns:
            支持的扩展名列表
        """
        return list(cls._LOADERS.keys())
