"""投诉数据模型单元测试"""

import pytest
from datetime import datetime
from src.models import Complaint


class TestComplaint:
    """Complaint 模型测试"""

    def test_from_dict_complete(self):
        """测试从完整字典创建 Complaint"""
        data = {
            "id": "C001",
            "timestamp": "2024-01-15 10:30:00",
            "complainant": "张三",
            "content": "医生态度不好",
            "department": "内科",
            "handling_result": "已处理"
        }
        complaint = Complaint.from_dict(data)

        assert complaint.id == "C001"
        assert complaint.timestamp == datetime(2024, 1, 15, 10, 30, 0)
        assert complaint.complainant == "张三"
        assert complaint.content == "医生态度不好"
        assert complaint.department == "内科"
        assert complaint.handling_result == "已处理"

    def test_from_dict_minimal(self):
        """测试从最小字典创建 Complaint"""
        data = {
            "id": "C002",
            "complainant": "李四",
            "content": "等待时间太长",
            "department": "急诊"
        }
        complaint = Complaint.from_dict(data)

        assert complaint.id == "C002"
        assert complaint.complainant == "李四"
        assert complaint.content == "等待时间太长"
        assert complaint.department == "急诊"
        assert complaint.handling_result is None

    def test_from_dict_missing_fields(self):
        """测试从缺少字段的字典创建 Complaint（使用默认值）"""
        data = {"id": "C003"}
        complaint = Complaint.from_dict(data)

        assert complaint.id == "C003"
        assert complaint.complainant == ""
        assert complaint.content == ""
        assert complaint.department == ""

    def test_to_dict(self):
        """测试转换为字典"""
        complaint = Complaint(
            id="C004",
            timestamp=datetime(2024, 2, 20, 14, 0, 0),
            complainant="王五",
            content="收费错误",
            department="收费处",
            handling_result="已退款"
        )
        result = complaint.to_dict()

        assert result["id"] == "C004"
        assert result["timestamp"] == "2024-02-20 14:00:00"
        assert result["complainant"] == "王五"
        assert result["content"] == "收费错误"
        assert result["department"] == "收费处"
        assert result["handling_result"] == "已退款"

    def test_validate_complete(self):
        """测试验证完整数据"""
        complaint = Complaint(
            id="C005",
            timestamp=datetime.now(),
            complainant="赵六",
            content="药品缺货",
            department="药房"
        )
        is_valid, errors = complaint.validate()

        assert is_valid is True
        assert len(errors) == 0

    def test_validate_missing_id(self):
        """测试验证缺失ID"""
        complaint = Complaint(
            id="",
            timestamp=datetime.now(),
            complainant="赵六",
            content="药品缺货",
            department="药房"
        )
        is_valid, errors = complaint.validate()

        assert is_valid is False
        assert "投诉ID不能为空" in errors

    def test_validate_missing_complainant(self):
        """测试验证缺失投诉人"""
        complaint = Complaint(
            id="C006",
            timestamp=datetime.now(),
            complainant="",
            content="药品缺货",
            department="药房"
        )
        is_valid, errors = complaint.validate()

        assert is_valid is False
        assert "投诉人不能为空" in errors

    def test_validate_missing_content(self):
        """测试验证缺失内容"""
        complaint = Complaint(
            id="C007",
            timestamp=datetime.now(),
            complainant="赵六",
            content="",
            department="药房"
        )
        is_valid, errors = complaint.validate()

        assert is_valid is False
        assert "投诉内容不能为空" in errors

    def test_validate_missing_department(self):
        """测试验证缺失科室"""
        complaint = Complaint(
            id="C008",
            timestamp=datetime.now(),
            complainant="赵六",
            content="药品缺货",
            department=""
        )
        is_valid, errors = complaint.validate()

        assert is_valid is False
        assert "被投诉科室不能为空" in errors

    def test_validate_multiple_errors(self):
        """测试验证多个错误"""
        complaint = Complaint(
            id="",
            timestamp=datetime.now(),
            complainant="",
            content="",
            department=""
        )
        is_valid, errors = complaint.validate()

        assert is_valid is False
        assert len(errors) == 4
