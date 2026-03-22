"""数据加载器单元测试"""

import csv
import os
import tempfile
from datetime import datetime
from pathlib import Path

import pandas as pd
import pytest

from src.loaders import CSVLoader, ExcelLoader, DataSourceFactory
from src.models import Complaint


class TestCSVLoader:
    """CSV加载器测试"""

    def test_load_csv_basic(self):
        """测试基本CSV加载"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False, encoding="utf-8"
        ) as f:
            writer = csv.DictWriter(
                f,
                fieldnames=["id", "timestamp", "complainant", "content", "department", "handling_result"],
            )
            writer.writeheader()
            writer.writerow({
                "id": "C001",
                "timestamp": "2024-01-15 10:30:00",
                "complainant": "张三",
                "content": "等待时间太长",
                "department": "内科",
                "handling_result": "已处理"
            })
            temp_path = f.name

        try:
            loader = CSVLoader()
            complaints = loader.load(temp_path)
            assert len(complaints) == 1
            assert complaints[0].id == "C001"
            assert complaints[0].complainant == "张三"
            assert complaints[0].content == "等待时间太长"
            assert complaints[0].department == "内科"
        finally:
            os.unlink(temp_path)

    def test_load_csv_multiple_rows(self):
        """测试加载多行数据"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False, encoding="utf-8"
        ) as f:
            writer = csv.DictWriter(
                f,
                fieldnames=["id", "timestamp", "complainant", "content", "department"],
            )
            writer.writeheader()
            for i in range(5):
                writer.writerow({
                    "id": f"C00{i+1}",
                    "timestamp": "2024-01-15",
                    "complainant": f"患者{i+1}",
                    "content": f"投诉内容{i+1}",
                    "department": "内科"
                })
            temp_path = f.name

        try:
            loader = CSVLoader()
            complaints = loader.load(temp_path)
            assert len(complaints) == 5
        finally:
            os.unlink(temp_path)

    def test_load_csv_gbk_encoding(self):
        """测试GBK编码"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False, encoding="gbk"
        ) as f:
            writer = csv.DictWriter(
                f,
                fieldnames=["id", "timestamp", "complainant", "content", "department"],
            )
            writer.writeheader()
            writer.writerow({
                "id": "C001",
                "timestamp": "2024-01-15",
                "complainant": "张三",
                "content": "测试内容",
                "department": "内科"
            })
            temp_path = f.name

        try:
            loader = CSVLoader(encoding="gbk")
            complaints = loader.load(temp_path)
            assert len(complaints) == 1
            assert complaints[0].complainant == "张三"
        finally:
            os.unlink(temp_path)

    def test_iter_load(self):
        """测试迭代加载"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False, encoding="utf-8"
        ) as f:
            writer = csv.DictWriter(
                f,
                fieldnames=["id", "timestamp", "complainant", "content", "department"],
            )
            writer.writeheader()
            for i in range(3):
                writer.writerow({
                    "id": f"C00{i+1}",
                    "timestamp": "2024-01-15",
                    "complainant": f"患者{i+1}",
                    "content": f"内容{i+1}",
                    "department": "内科"
                })
            temp_path = f.name

        try:
            loader = CSVLoader()
            count = 0
            for complaint in loader.iter_load(temp_path):
                assert isinstance(complaint, Complaint)
                count += 1
            assert count == 3
        finally:
            os.unlink(temp_path)


class TestExcelLoader:
    """Excel加载器测试"""

    def test_load_excel_basic(self):
        """测试基本Excel加载"""
        with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
            temp_path = f.name

        try:
            # 创建测试数据
            df = pd.DataFrame({
                "id": ["C001", "C002"],
                "timestamp": ["2024-01-15 10:30:00", "2024-01-16 14:20:00"],
                "complainant": ["张三", "李四"],
                "content": ["等待时间长", "医生态度差"],
                "department": ["内科", "外科"],
                "handling_result": ["已处理", "处理中"]
            })
            df.to_excel(temp_path, index=False)

            loader = ExcelLoader()
            complaints = loader.load(temp_path)
            assert len(complaints) == 2
            assert complaints[0].id == "C001"
            assert complaints[1].complainant == "李四"
        finally:
            os.unlink(temp_path)

    def test_load_excel_multiple_rows(self):
        """测试加载多行数据"""
        with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
            temp_path = f.name

        try:
            df = pd.DataFrame([
                {"id": f"C00{i}", "timestamp": "2024-01-15", "complainant": f"患者{i}",
                 "content": f"内容{i}", "department": "内科"}
                for i in range(1, 6)
            ])
            df.to_excel(temp_path, index=False)

            loader = ExcelLoader()
            complaints = loader.load(temp_path)
            assert len(complaints) == 5
        finally:
            os.unlink(temp_path)

    def test_iter_load(self):
        """测试迭代加载"""
        with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
            temp_path = f.name

        try:
            df = pd.DataFrame({
                "id": ["C001", "C002", "C003"],
                "timestamp": ["2024-01-15"] * 3,
                "complainant": ["张三", "李四", "王五"],
                "content": ["内容1", "内容2", "内容3"],
                "department": ["内科", "外科", "儿科"]
            })
            df.to_excel(temp_path, index=False)

            loader = ExcelLoader()
            count = 0
            for complaint in loader.iter_load(temp_path):
                assert isinstance(complaint, Complaint)
                count += 1
            assert count == 3
        finally:
            os.unlink(temp_path)


class TestDataSourceFactory:
    """数据源工厂测试"""

    def test_get_csv_loader(self):
        """测试获取CSV加载器"""
        loader = DataSourceFactory.get_loader("test.csv")
        assert isinstance(loader, CSVLoader)

    def test_get_excel_loader(self):
        """测试获取Excel加载器"""
        loader = DataSourceFactory.get_loader("test.xlsx")
        assert isinstance(loader, ExcelLoader)

        loader = DataSourceFactory.get_loader("test.xls")
        assert isinstance(loader, ExcelLoader)

    def test_unsupported_extension(self):
        """测试不支持的文件类型"""
        with pytest.raises(ValueError) as exc_info:
            DataSourceFactory.get_loader("test.txt")
        assert "不支持的文件类型" in str(exc_info.value)

    def test_load_convenience_method(self):
        """测试便捷加载方法"""
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".csv", delete=False, encoding="utf-8"
        ) as f:
            writer = csv.DictWriter(
                f,
                fieldnames=["id", "timestamp", "complainant", "content", "department"],
            )
            writer.writeheader()
            writer.writerow({
                "id": "C001",
                "timestamp": "2024-01-15",
                "complainant": "张三",
                "content": "测试",
                "department": "内科"
            })
            temp_path = f.name

        try:
            complaints = DataSourceFactory.load(temp_path)
            assert len(complaints) == 1
            assert complaints[0].id == "C001"
        finally:
            os.unlink(temp_path)

    def test_supported_extensions(self):
        """测试支持的文件扩展名"""
        exts = DataSourceFactory.supported_extensions()
        assert ".csv" in exts
        assert ".xlsx" in exts
        assert ".xls" in exts
