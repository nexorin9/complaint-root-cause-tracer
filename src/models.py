"""数据模型模块 - 定义投诉数据结构"""

from dataclasses import dataclass
from datetime import datetime


@dataclass
class Complaint:
    """投诉数据类

    属性:
        id: 投诉唯一标识
        timestamp: 投诉时间
        complainant: 投诉人
        content: 投诉内容
        department: 被投诉科室
        handling_result: 处理结果
    """
    id: str
    timestamp: datetime
    complainant: str
    content: str
    department: str
    handling_result: str | None = None

    @classmethod
    def from_dict(cls, data: dict) -> "Complaint":
        """从字典创建 Complaint 实例

        Args:
            data: 包含投诉数据的字典

        Returns:
            Complaint 实例
        """
        # 解析时间戳
        timestamp = data.get("timestamp")
        if isinstance(timestamp, str):
            # 尝试多种时间格式
            parsed_ts: datetime | None = None
            for fmt in ["%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%Y/%m/%d %H:%M:%S", "%Y/%m/%d"]:
                try:
                    parsed_ts = datetime.strptime(timestamp, fmt)
                    break
                except ValueError:
                    continue
            timestamp = parsed_ts if parsed_ts is not None else datetime.now()
        elif timestamp is None:
            timestamp = datetime.now()

        return cls(
            id=str(data.get("id", "")),
            timestamp=timestamp,
            complainant=str(data.get("complainant", "")),
            content=str(data.get("content", "")),
            department=str(data.get("department", "")),
            handling_result=data.get("handling_result")
        )

    def to_dict(self) -> dict:
        """转换为字典

        Returns:
            投诉数据的字典表示
        """
        return {
            "id": self.id,
            "timestamp": self.timestamp.strftime("%Y-%m-%d %H:%M:%S"),
            "complainant": self.complainant,
            "content": self.content,
            "department": self.department,
            "handling_result": self.handling_result
        }

    def validate(self) -> tuple[bool, list[str]]:
        """验证字段完整性

        Returns:
            (是否有效, 错误信息列表)
        """
        errors = []

        if not self.id:
            errors.append("投诉ID不能为空")

        if not self.complainant:
            errors.append("投诉人不能为空")

        if not self.content:
            errors.append("投诉内容不能为空")

        if not self.department:
            errors.append("被投诉科室不能为空")

        return len(errors) == 0, errors
