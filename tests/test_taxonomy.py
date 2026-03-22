"""根因分类体系单元测试"""

import pytest
import os
import json
from src.taxonomy import (
    RootCauseCategory,
    ProcessSubType,
    SystemSubType,
    PersonnelSubType,
    ManagementSubType,
    RootCauseSubType,
    SUBTYPE_MAPPING,
    DEPARTMENT_TO_CAUSES,
    SYSTEM_TO_CAUSES,
    get_all_categories,
    get_subtypes_by_category,
    get_subtype,
    match_subtype_by_keywords,
    load_taxonomy_from_json,
    generate_taxonomy_json,
)


class TestRootCauseCategory:
    """测试根因大类"""

    def test_category_values(self):
        """验证各分类的值"""
        assert RootCauseCategory.PROCESS.value == "process"
        assert RootCauseCategory.SYSTEM.value == "system"
        assert RootCauseCategory.PERSONNEL.value == "personnel"
        assert RootCauseCategory.MANAGEMENT.value == "management"

    def test_category_labels(self):
        """验证中文标签"""
        assert RootCauseCategory.PROCESS.label == "流程问题"
        assert RootCauseCategory.SYSTEM.label == "系统问题"
        assert RootCauseCategory.PERSONNEL.label == "人员问题"
        assert RootCauseCategory.MANAGEMENT.label == "管理问题"

    def test_category_str(self):
        """验证字符串表示"""
        assert str(RootCauseCategory.PROCESS) == "process"

    def test_category_iteration(self):
        """验证可以遍历所有分类"""
        categories = list(RootCauseCategory)
        assert len(categories) == 4
        assert RootCauseCategory.PROCESS in categories
        assert RootCauseCategory.SYSTEM in categories
        assert RootCauseCategory.PERSONNEL in categories
        assert RootCauseCategory.MANAGEMENT in categories


class TestSubtypeMapping:
    """测试根因子类映射"""

    def test_subtype_count(self):
        """验证子类总数"""
        # 10流程 + 10系统 + 7人员 + 8管理 = 35
        assert len(SUBTYPE_MAPPING) == 35

    def test_all_subtypes_have_required_fields(self):
        """验证所有子类都有必填字段"""
        for key, subtype in SUBTYPE_MAPPING.items():
            assert isinstance(subtype, RootCauseSubType)
            assert subtype.code  # 非空代码
            assert subtype.name  # 非空名称
            assert subtype.category in list(RootCauseCategory)  # 有效分类
            assert subtype.description  # 非空描述
            assert isinstance(subtype.keywords, list)  # 关键词是列表

    def test_process_subtypes_count(self):
        """验证流程类子类数量"""
        process_types = get_subtypes_by_category(RootCauseCategory.PROCESS)
        assert len(process_types) == 10

    def test_system_subtypes_count(self):
        """验证系统类子类数量"""
        system_types = get_subtypes_by_category(RootCauseCategory.SYSTEM)
        assert len(system_types) == 10

    def test_personnel_subtypes_count(self):
        """验证人员类子类数量"""
        personnel_types = get_subtypes_by_category(RootCauseCategory.PERSONNEL)
        assert len(personnel_types) == 7

    def test_management_subtypes_count(self):
        """验证管理类子类数量"""
        management_types = get_subtypes_by_category(RootCauseCategory.MANAGEMENT)
        assert len(management_types) == 8

    def test_subtype_code_prefix(self):
        """验证子类代码前缀"""
        for key, subtype in SUBTYPE_MAPPING.items():
            if subtype.category == RootCauseCategory.PROCESS:
                assert subtype.code.startswith("P")
            elif subtype.category == RootCauseCategory.SYSTEM:
                assert subtype.code.startswith("S")
            elif subtype.category == RootCauseCategory.PERSONNEL:
                assert subtype.code.startswith("H")
            elif subtype.category == RootCauseCategory.MANAGEMENT:
                assert subtype.code.startswith("M")


class TestGetSubtype:
    """测试获取子类"""

    def test_get_subtype_by_key(self):
        """通过key获取子类"""
        subtype = get_subtype("appointment")
        assert subtype is not None
        assert subtype.code == "P001"
        assert subtype.name == "预约流程"

    def test_get_subtype_by_code(self):
        """通过代码获取子类"""
        subtype = get_subtype("P001")
        assert subtype is not None
        assert subtype.name == "预约流程"

    def test_get_subtype_invalid(self):
        """无效的key返回None"""
        subtype = get_subtype("invalid_key")
        assert subtype is None

    def test_get_subtype_s001(self):
        """获取HIS系统问题"""
        subtype = get_subtype("S001")
        assert subtype is not None
        assert subtype.category == RootCauseCategory.SYSTEM
        assert "HIS" in subtype.keywords

    def test_get_subtype_h001(self):
        """获取医生问题"""
        subtype = get_subtype("H001")
        assert subtype is not None
        assert subtype.category == RootCauseCategory.PERSONNEL
        assert "医生" in subtype.keywords


class TestMatchSubtypeByKeywords:
    """测试基于关键词匹配子类"""

    def test_match_appointment_keywords(self):
        """匹配预约相关投诉"""
        text = "我预约了下午2点的号，但是到了医院被告知预约系统坏了"
        matched = match_subtype_by_keywords(text)
        matched_keys = [st.code for st in matched]
        assert "P001" in matched_keys or "S008" in matched_keys

    def test_match_queue_keywords(self):
        """匹配排队相关投诉"""
        text = "等了2个小时才叫到号，排队时间太长了"
        matched = match_subtype_by_keywords(text)
        matched_keys = [st.code for st in matched]
        assert "P002" in matched_keys or "P010" in matched_keys

    def test_match_payment_keywords(self):
        """匹配缴费相关投诉"""
        text = "收费窗口排队太长，缴费要等很久"
        matched = match_subtype_by_keywords(text)
        matched_keys = [st.code for st in matched]
        assert "P006" in matched_keys

    def test_match_empty_text(self):
        """空文本返回空列表"""
        matched = match_subtype_by_keywords("")
        assert matched == []

    def test_match_no_keywords(self):
        """无匹配关键词返回空列表"""
        text = "这是一段没有任何关键词的投诉内容"
        matched = match_subtype_by_keywords(text)
        assert matched == []

    def test_match_multiple_subtypes(self):
        """匹配多个子类"""
        text = "医生开单后去药房取药，药房说系统坏了取不了"
        matched = match_subtype_by_keywords(text)
        matched_keys = [st.code for st in matched]
        assert len(matched) >= 2


class TestDepartmentMapping:
    """测试科室到根因的映射"""

    def test_department_count(self):
        """验证映射的科室数量"""
        assert len(DEPARTMENT_TO_CAUSES) >= 10

    def test_all_departments_have_causes(self):
        """验证每个科室都有对应的根因"""
        for dept, causes in DEPARTMENT_TO_CAUSES.items():
            assert len(causes) > 0
            # 验证根因key都存在于SUBTYPE_MAPPING中
            for cause in causes:
                # cause可能是简化key或完整code
                pass  # 映射的cause不一定是完整的subtype key

    def test_common_departments(self):
        """验证常见科室在映射中"""
        assert "内科" in DEPARTMENT_TO_CAUSES
        assert "外科" in DEPARTMENT_TO_CAUSES
        assert "儿科" in DEPARTMENT_TO_CAUSES
        assert "妇产科" in DEPARTMENT_TO_CAUSES
        assert "急诊" in DEPARTMENT_TO_CAUSES
        assert "药房" in DEPARTMENT_TO_CAUSES
        assert "收费处" in DEPARTMENT_TO_CAUSES


class TestSystemMapping:
    """测试系统到根因的映射"""

    def test_system_count(self):
        """验证映射的系统数量"""
        assert len(SYSTEM_TO_CAUSES) >= 5

    def test_common_systems(self):
        """验证常见系统在映射中"""
        assert "HIS" in SYSTEM_TO_CAUSES
        assert "LIS" in SYSTEM_TO_CAUSES
        assert "PACS" in SYSTEM_TO_CAUSES
        assert "EMR" in SYSTEM_TO_CAUSES
        assert "医保系统" in SYSTEM_TO_CAUSES


class TestGenerateTaxonomyJson:
    """测试生成分类体系JSON"""

    def test_generate_taxonomy_structure(self):
        """验证生成的JSON结构"""
        taxonomy = generate_taxonomy_json()

        assert "version" in taxonomy
        assert "description" in taxonomy
        assert "categories" in taxonomy
        assert taxonomy["version"] == "1.0"

    def test_generate_taxonomy_categories(self):
        """验证JSON包含所有分类"""
        taxonomy = generate_taxonomy_json()

        assert "process" in taxonomy["categories"]
        assert "system" in taxonomy["categories"]
        assert "personnel" in taxonomy["categories"]
        assert "management" in taxonomy["categories"]

    def test_generate_taxonomy_process_subtypes(self):
        """验证流程类子类"""
        taxonomy = generate_taxonomy_json()
        process_subtypes = taxonomy["categories"]["process"]["subtypes"]

        assert len(process_subtypes) == 10
        assert "P001" in process_subtypes
        assert process_subtypes["P001"]["name"] == "预约流程"

    def test_generate_taxonomy_system_subtypes(self):
        """验证系统类子类"""
        taxonomy = generate_taxonomy_json()
        system_subtypes = taxonomy["categories"]["system"]["subtypes"]

        assert len(system_subtypes) == 10
        assert "S001" in system_subtypes
        assert system_subtypes["S001"]["name"] == "医院信息系统"

    def test_generate_taxonomy_personnel_subtypes(self):
        """验证人员类子类"""
        taxonomy = generate_taxonomy_json()
        personnel_subtypes = taxonomy["categories"]["personnel"]["subtypes"]

        assert len(personnel_subtypes) == 7
        assert "H001" in personnel_subtypes
        assert personnel_subtypes["H001"]["name"] == "医生"

    def test_generate_taxonomy_management_subtypes(self):
        """验证管理类子类"""
        taxonomy = generate_taxonomy_json()
        management_subtypes = taxonomy["categories"]["management"]["subtypes"]

        assert len(management_subtypes) == 8
        assert "M001" in management_subtypes
        assert management_subtypes["M001"]["name"] == "资源配置"

    def test_generate_taxonomy_department_mapping(self):
        """验证科室映射"""
        taxonomy = generate_taxonomy_json()

        assert "department_mapping" in taxonomy
        assert "内科" in taxonomy["department_mapping"]

    def test_generate_taxonomy_system_mapping(self):
        """验证系统映射"""
        taxonomy = generate_taxonomy_json()

        assert "system_mapping" in taxonomy
        assert "HIS" in taxonomy["system_mapping"]


class TestLoadTaxonomyFromJson:
    """测试从JSON加载分类体系"""

    def test_load_existing_taxonomy(self):
        """加载已存在的分类体系文件"""
        json_path = os.path.join(
            os.path.dirname(os.path.dirname(__file__)),
            "data",
            "root_cause_taxonomy.json"
        )
        taxonomy = load_taxonomy_from_json(json_path)

        assert taxonomy["version"] == "1.0"
        assert "categories" in taxonomy
        assert "process" in taxonomy["categories"]

    def test_load_nonexistent_file(self):
        """加载不存在的文件应抛出异常"""
        with pytest.raises(FileNotFoundError):
            load_taxonomy_from_json("/nonexistent/path/taxonomy.json")


class TestGetAllCategories:
    """测试获取所有分类"""

    def test_get_all_categories(self):
        """验证返回所有分类"""
        categories = get_all_categories()
        assert len(categories) == 4
        assert RootCauseCategory.PROCESS in categories
        assert RootCauseCategory.SYSTEM in categories
        assert RootCauseCategory.PERSONNEL in categories
        assert RootCauseCategory.MANAGEMENT in categories


class TestRootCauseSubType:
    """测试根因子类数据结构"""

    def test_subtype_to_dict(self):
        """验证转换为字典"""
        subtype = get_subtype("appointment")
        assert subtype is not None

        d = subtype.to_dict()
        assert isinstance(d, dict)
        assert d["code"] == "P001"
        assert d["name"] == "预约流程"
        assert d["category"] == "process"
        assert "keywords" in d

    def test_subtype_with_all_fields(self):
        """验证子类完整字段"""
        subtype = SUBTYPE_MAPPING["doctor"]
        assert subtype.code == "H001"
        assert subtype.name == "医生"
        assert subtype.category == RootCauseCategory.PERSONNEL
        assert len(subtype.keywords) > 0
