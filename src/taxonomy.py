"""根因分类体系模块 - 定义投诉根因的分类结构"""

import json
import os
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, cast


class RootCauseCategory(Enum):
    """根因大类枚举"""
    PROCESS = "process"           # 流程问题
    SYSTEM = "system"             # 系统问题
    PERSONNEL = "personnel"       # 人员问题
    MANAGEMENT = "management"     # 管理问题

    def __str__(self) -> str:
        return self.value

    @property
    def label(self) -> str:
        """返回中文标签"""
        labels = {
            "process": "流程问题",
            "system": "系统问题",
            "personnel": "人员问题",
            "management": "管理问题"
        }
        return labels[self.value]


class ProcessSubType(Enum):
    """流程问题子类"""
    APPOINTMENT = "appointment"               # 预约流程
    CONSULTATION = "consultation"             # 就诊流程
    ADMISSION = "admission"                   # 入院流程
    DISCHARGE = "discharge"                   # 出院流程
    TRANSFER = "transfer"                     # 转科流程
    PAYMENT = "payment"                       # 缴费流程
    PRESCRIPTION = "prescription"             # 取药/发药流程
    EXAMINATION = "examination"              # 检查流程
    REFUND = "refund"                        # 退费流程
    QUEUE = "queue"                           # 排队叫号流程


class SystemSubType(Enum):
    """系统问题子类"""
    HIS = "his"                               # 医院信息系统
    LIS = "lis"                               # 检验信息系统
    PACS = "pacs"                             # 影像归档和通信系统
    RIS = "ris"                               # 放射信息系统
    EMR = "emr"                               # 电子病历系统
    PHIS = "phis"                             # 公共卫生信息系统
    INSURANCE = "insurance"                  # 医保系统
    APPOINTMENT_SYS = "appointment_sys"       # 预约系统
    QUEUE_SYS = "queue_sys"                   # 叫号系统
    REGISTRATION_SYS = "registration_sys"     # 挂号系统


class PersonnelSubType(Enum):
    """人员问题子类"""
    DOCTOR = "doctor"                         # 医生
    NURSE = "nurse"                           # 护士
    TECHNICIAN = "technician"                 # 技师
    PHARMACIST = "pharmacist"                 # 药师
    RECEPTIONIST = "receptionist"             # 挂号/收费员
    ADMIN = "admin"                           # 行政人员
    SUPPORT_STAFF = "support_staff"           # 护工/保洁/保安


class ManagementSubType(Enum):
    """管理问题子类"""
    RESOURCE_ALLOCATION = "resource_allocation"  # 资源配置
    SCHEDULING = "scheduling"                     # 排班管理
    TRAINING = "training"                         # 培训不足
    SUPERVISION = "supervision"                   # 监督不足
    POLICY = "policy"                             # 制度/政策
    COMMUNICATION = "communication"                # 沟通协调
    SAFETY = "safety"                             # 安全管理
    PERFORMANCE = "performance"                   # 绩效管理


@dataclass
class RootCauseSubType:
    """根因子类数据结构"""
    code: str
    name: str
    category: RootCauseCategory
    description: str
    keywords: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "code": self.code,
            "name": self.name,
            "category": self.category.value,
            "description": self.description,
            "keywords": self.keywords
        }


# 预定义的根因子类映射
SUBTYPE_MAPPING: dict[str, RootCauseSubType] = {
    # 流程问题
    "appointment": RootCauseSubType(
        code="P001",
        name="预约流程",
        category=RootCauseCategory.PROCESS,
        description="预约挂号、预约检查等流程不合理或执行不到位",
        keywords=["预约", "挂号", "预约号", "预约检查"]
    ),
    "consultation": RootCauseSubType(
        code="P002",
        name="就诊流程",
        category=RootCauseCategory.PROCESS,
        description="问诊、诊断、治疗等就诊环节存在问题和延误",
        keywords=["就诊", "问诊", "诊断", "排队", "等待"]
    ),
    "admission": RootCauseSubType(
        code="P003",
        name="入院流程",
        category=RootCauseCategory.PROCESS,
        description="入院登记、病房安排等流程不畅",
        keywords=["入院", "住院", "床位", "病房"]
    ),
    "discharge": RootCauseSubType(
        code="P004",
        name="出院流程",
        category=RootCauseCategory.PROCESS,
        description="出院结算、文件办理等流程复杂或缓慢",
        keywords=["出院", "结算", "出院手续"]
    ),
    "transfer": RootCauseSubType(
        code="P005",
        name="转科流程",
        category=RootCauseCategory.PROCESS,
        description="患者转科、会诊等流程存在问题",
        keywords=["转科", "会诊", "转诊"]
    ),
    "payment": RootCauseSubType(
        code="P006",
        name="缴费流程",
        category=RootCauseCategory.PROCESS,
        description="费用缴纳、费用查询等环节不便捷",
        keywords=["缴费", "收费", "费用", "付款"]
    ),
    "prescription": RootCauseSubType(
        code="P007",
        name="取药/发药流程",
        category=RootCauseCategory.PROCESS,
        description="药房取药、处方发药等流程问题",
        keywords=["取药", "药房", "药品", "缺货", "发药"]
    ),
    "examination": RootCauseSubType(
        code="P008",
        name="检查流程",
        category=RootCauseCategory.PROCESS,
        description="检查预约、检查等待、报告获取等流程问题",
        keywords=["检查", "报告", "CT", "MRI", "超声", "化验"]
    ),
    "refund": RootCauseSubType(
        code="P009",
        name="退费流程",
        category=RootCauseCategory.PROCESS,
        description="费用退还流程复杂或不合理",
        keywords=["退费", "退款", "退还"]
    ),
    "queue": RootCauseSubType(
        code="P010",
        name="排队叫号流程",
        category=RootCauseCategory.PROCESS,
        description="排队管理、叫号系统等问题",
        keywords=["排队", "叫号", "插队", "顺序"]
    ),

    # 系统问题
    "his": RootCauseSubType(
        code="S001",
        name="医院信息系统",
        category=RootCauseCategory.SYSTEM,
        description="HIS系统故障、数据错误、功能缺陷等问题",
        keywords=["HIS", "系统", "宕机", "崩溃", "故障"]
    ),
    "lis": RootCauseSubType(
        code="S002",
        name="检验信息系统",
        category=RootCauseCategory.SYSTEM,
        description="LIS系统问题导致检验报告延误或错误",
        keywords=["LIS", "检验系统", "化验系统"]
    ),
    "pacs": RootCauseSubType(
        code="S003",
        name="影像归档和通信系统",
        category=RootCauseCategory.SYSTEM,
        description="PACS系统问题导致影像查看困难",
        keywords=["PACS", "影像", "CT", "MRI", "X光"]
    ),
    "ris": RootCauseSubType(
        code="S004",
        name="放射信息系统",
        category=RootCauseCategory.SYSTEM,
        description="RIS系统问题",
        keywords=["RIS", "放射"]
    ),
    "emr": RootCauseSubType(
        code="S005",
        name="电子病历系统",
        category=RootCauseCategory.SYSTEM,
        description="EMR系统问题导致病历书写、查看困难",
        keywords=["EMR", "电子病历", "病历系统"]
    ),
    "phis": RootCauseSubType(
        code="S006",
        name="公共卫生信息系统",
        category=RootCauseCategory.SYSTEM,
        description="PHIS系统对接或数据问题",
        keywords=["PHIS", "公卫"]
    ),
    "insurance": RootCauseSubType(
        code="S007",
        name="医保系统",
        category=RootCauseCategory.SYSTEM,
        description="医保报销、医保结算系统问题",
        keywords=["医保", "社保", "报销"]
    ),
    "appointment_sys": RootCauseSubType(
        code="S008",
        name="预约系统",
        category=RootCauseCategory.SYSTEM,
        description="在线预约平台、预约挂号系统问题",
        keywords=["预约系统", "网上预约", "预约平台"]
    ),
    "queue_sys": RootCauseSubType(
        code="S009",
        name="叫号系统",
        category=RootCauseCategory.SYSTEM,
        description="智能叫号、自助签到等系统故障",
        keywords=["叫号系统", "签到机", "自助机"]
    ),
    "registration_sys": RootCauseSubType(
        code="S010",
        name="挂号系统",
        category=RootCauseCategory.SYSTEM,
        description="挂号系统故障或数据问题",
        keywords=["挂号系统", "自助挂号"]
    ),

    # 人员问题
    "doctor": RootCauseSubType(
        code="H001",
        name="医生",
        category=RootCauseCategory.PERSONNEL,
        description="医生服务态度、专业水平、沟通能力等问题",
        keywords=["医生", "大夫", "问诊", "态度"]
    ),
    "nurse": RootCauseSubType(
        code="H002",
        name="护士",
        category=RootCauseCategory.PERSONNEL,
        description="护士服务态度、护理质量等问题",
        keywords=["护士", "护理", "打针", "换药"]
    ),
    "technician": RootCauseSubType(
        code="H003",
        name="技师",
        category=RootCauseCategory.PERSONNEL,
        description="检验技师、影像技师操作或服务问题",
        keywords=["技师", "检验员", "操作"]
    ),
    "pharmacist": RootCauseSubType(
        code="H004",
        name="药师",
        category=RootCauseCategory.PERSONNEL,
        description="药师发药、用药指导等服务问题",
        keywords=["药师", "发药", "用药"]
    ),
    "receptionist": RootCauseSubType(
        code="H005",
        name="挂号/收费员",
        category=RootCauseCategory.PERSONNEL,
        description="窗口人员服务态度、效率问题",
        keywords=["收费员", "挂号员", "窗口"]
    ),
    "admin": RootCauseSubType(
        code="H006",
        name="行政人员",
        category=RootCauseCategory.PERSONNEL,
        description="医院行政人员服务或协调问题",
        keywords=["行政", "办公"]
    ),
    "support_staff": RootCauseSubType(
        code="H007",
        name="护工/保洁/保安",
        category=RootCauseCategory.PERSONNEL,
        description="辅助人员服务态度和工作质量问题",
        keywords=["护工", "保洁", "保安", "导医"]
    ),

    # 管理问题
    "resource_allocation": RootCauseSubType(
        code="M001",
        name="资源配置",
        category=RootCauseCategory.MANAGEMENT,
        description="医疗资源（床位、设备、药品）配置不合理",
        keywords=["资源", "床位", "设备", "药品"]
    ),
    "scheduling": RootCauseSubType(
        code="M002",
        name="排班管理",
        category=RootCauseCategory.MANAGEMENT,
        description="医护人员排班不合理导致服务不足",
        keywords=["排班", "人手", "值班"]
    ),
    "training": RootCauseSubType(
        code="M003",
        name="培训不足",
        category=RootCauseCategory.MANAGEMENT,
        description="人员培训不足导致服务能力欠缺",
        keywords=["培训", "学习"]
    ),
    "supervision": RootCauseSubType(
        code="M004",
        name="监督不足",
        category=RootCauseCategory.MANAGEMENT,
        description="服务质量监督不到位",
        keywords=["监督", "考核", "检查"]
    ),
    "policy": RootCauseSubType(
        code="M005",
        name="制度/政策",
        category=RootCauseCategory.MANAGEMENT,
        description="医院制度或政策不合理或执行不到位",
        keywords=["制度", "政策", "规定", "流程"]
    ),
    "communication": RootCauseSubType(
        code="M006",
        name="沟通协调",
        category=RootCauseCategory.MANAGEMENT,
        description="部门间沟通协调不畅",
        keywords=["沟通", "协调", "推诿", "踢皮球"]
    ),
    "safety": RootCauseSubType(
        code="M007",
        name="安全管理",
        category=RootCauseCategory.MANAGEMENT,
        description="医院安全管理存在隐患",
        keywords=["安全", "隐患", "事故"]
    ),
    "performance": RootCauseSubType(
        code="M008",
        name="绩效管理",
        category=RootCauseCategory.MANAGEMENT,
        description="绩效考核、激励制度不合理",
        keywords=["绩效", "考核", "激励"]
    ),
}

# 科室到根因的映射关系
DEPARTMENT_TO_CAUSES: dict[str, list[str]] = {
    "内科": ["consultation", "doctor", "scheduling", "emr", "communication"],
    "外科": ["consultation", "doctor", "surgery_schedule", "emr"],
    "儿科": ["consultation", "doctor", "nurse", "queue", "scheduling"],
    "妇产科": ["consultation", "doctor", "nurse", "admission", "emr"],
    "急诊": ["emergency", "doctor", "nurse", "queue", "system_crash"],
    "药房": ["prescription", "pharmacist", "phis", "drug_stock"],
    "收费处": ["payment", "receptionist", "his", "refund"],
    "检验科": ["examination", "technician", "lis", "report_delay"],
    "影像科": ["examination", "technician", "pacs", "report_delay"],
    "放射科": ["examination", "technician", "ris", "pacs"],
    "超声科": ["examination", "technician", "pacs"],
    "内科门诊": ["appointment", "queue", "doctor", "emr"],
    "外科门诊": ["appointment", "queue", "doctor", "emr"],
    "体检科": ["appointment", "queue", "report_delay", "communication"],
    "住院部": ["admission", "discharge", "nurse", "bed_allocation"],
    "ICU": ["consultation", "nurse", "equipment", "safety"],
    "手术室": ["surgery_schedule", "doctor", "nurse", "equipment"],
    "行政": ["admin", "policy", "communication", "supervision"],
    "导诊台": ["receptionist", "support_staff", "queue", "appointment"],
    "挂号处": ["registration_sys", "receptionist", "appointment", "queue"],
}

# 系统到根因的映射
SYSTEM_TO_CAUSES: dict[str, list[str]] = {
    "HIS": ["his", "payment", "registration_sys"],
    "LIS": ["lis", "examination", "report_delay"],
    "PACS": ["pacs", "examination", "report_delay"],
    "EMR": ["emr", "consultation", "doctor"],
    "医保系统": ["insurance", "payment", "refund"],
    "预约系统": ["appointment_sys", "appointment", "queue"],
    "叫号系统": ["queue_sys", "queue"],
}


def get_all_categories() -> list[RootCauseCategory]:
    """获取所有根因大类"""
    return list(RootCauseCategory)


def get_subtypes_by_category(category: RootCauseCategory) -> list[RootCauseSubType]:
    """获取指定大类下的所有子类"""
    return [st for st in SUBTYPE_MAPPING.values() if st.category == category]


def get_subtype(code_or_key: str) -> RootCauseSubType | None:
    """根据代码或关键字获取子类"""
    # 先尝试直接匹配
    if code_or_key in SUBTYPE_MAPPING:
        return SUBTYPE_MAPPING[code_or_key]
    # 尝试通过代码匹配
    for st in SUBTYPE_MAPPING.values():
        if st.code == code_or_key:
            return st
    return None


def match_subtype_by_keywords(text: str) -> list[RootCauseSubType]:
    """根据文本内容匹配可能的根因子类"""
    text_lower = text.lower()
    matched: list[RootCauseSubType] = []
    for subtype in SUBTYPE_MAPPING.values():
        for keyword in subtype.keywords:
            if keyword in text_lower:
                if subtype not in matched:
                    matched.append(subtype)
                break
    return matched


def load_taxonomy_from_json(json_path: str) -> dict:
    """从JSON文件加载分类体系配置"""
    if not os.path.exists(json_path):
        raise FileNotFoundError(f"分类体系配置文件不存在: {json_path}")

    with open(json_path, encoding="utf-8") as f:
        return cast(dict[Any, Any], json.load(f))


def save_taxonomy_to_json(taxonomy: dict, json_path: str) -> None:
    """保存分类体系配置到JSON文件"""
    os.makedirs(os.path.dirname(json_path) if os.path.dirname(json_path) else ".", exist_ok=True)
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(taxonomy, f, ensure_ascii=False, indent=2)


def generate_taxonomy_json() -> dict:
    """生成完整的分类体系JSON配置"""
    taxonomy: dict[str, Any] = {
        "version": "1.0",
        "description": "投诉根因分类体系",
        "categories": {}
    }

    for category in RootCauseCategory:
        subtypes = get_subtypes_by_category(category)
        taxonomy["categories"][category.value] = {
            "label": category.label,
            "subtypes": {
                st.code: {
                    "name": st.name,
                    "description": st.description,
                    "keywords": st.keywords
                }
                for st in subtypes
            }
        }

    taxonomy["department_mapping"] = DEPARTMENT_TO_CAUSES
    taxonomy["system_mapping"] = SYSTEM_TO_CAUSES

    return taxonomy
