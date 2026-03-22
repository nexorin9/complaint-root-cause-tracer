"""根因分类器单元测试"""

import pytest
from src.classifier import (
    ClassifiedCause,
    PriorityAssigner,
    PriorityLevel,
    RootCauseClassifier,
)
from src.reasoning import CausalityChain
from src.taxonomy import RootCauseCategory, SUBTYPE_MAPPING


class TestRootCauseClassifier:
    """RootCauseClassifier 单元测试"""

    def test_classify_chain_by_keywords(self):
        """测试通过关键词匹配进行分类"""
        classifier = RootCauseClassifier()

        # 测试流程问题
        chain = CausalityChain(
            level=0,
            effect="患者在收费处等待时间过长",
            cause="排队流程不合理",
            reasoning="测试推理"
        )
        result = classifier.classify_chain(chain)
        assert result.category == RootCauseCategory.PROCESS
        assert result.subtype is not None
        assert result.subtype.category == RootCauseCategory.PROCESS

    def test_classify_chain_system_issue(self):
        """测试系统问题分类"""
        classifier = RootCauseClassifier()

        chain = CausalityChain(
            level=0,
            effect="医生无法打开电子病历",
            cause="EMR系统崩溃",
            reasoning="系统故障"
        )
        result = classifier.classify_chain(chain)
        assert result.category == RootCauseCategory.SYSTEM

    def test_classify_chain_personnel_issue(self):
        """测试人员问题分类"""
        classifier = RootCauseClassifier()

        chain = CausalityChain(
            level=0,
            effect="患者抱怨医生态度冷漠",
            cause="医生服务态度差",
            reasoning="人员服务问题"
        )
        result = classifier.classify_chain(chain)
        assert result.category == RootCauseCategory.PERSONNEL

    def test_classify_chain_management_issue(self):
        """测试管理问题分类"""
        classifier = RootCauseClassifier()

        chain = CausalityChain(
            level=0,
            effect="科室排班混乱",
            cause="排班管理制度不完善",
            reasoning="管理问题"
        )
        result = classifier.classify_chain(chain)
        assert result.category == RootCauseCategory.MANAGEMENT

    def test_classify_chain_with_department(self):
        """测试带科室信息的分类"""
        classifier = RootCauseClassifier(department="药房")

        chain = CausalityChain(
            level=0,
            effect="患者取药等待时间长",
            cause="药房人员配置不足",
            reasoning="测试"
        )
        result = classifier.classify_chain(chain)
        assert result.category in [RootCauseCategory.PROCESS, RootCauseCategory.MANAGEMENT]

    def test_classify_chains_batch(self):
        """测试批量分类"""
        classifier = RootCauseClassifier()

        chains = [
            CausalityChain(level=0, effect="等待长", cause="排队问题", reasoning=""),
            CausalityChain(level=0, effect="系统崩", cause="HIS故障", reasoning=""),
            CausalityChain(level=0, effect="态度差", cause="医生服务", reasoning=""),
        ]
        results = classifier.classify_chains(chains)
        assert len(results) == 3
        assert all(isinstance(r, ClassifiedCause) for r in results)

    def test_classify_report(self):
        """测试报告分类汇总"""
        classifier = RootCauseClassifier()

        chains = [
            CausalityChain(
                level=0,
                effect="等待长",
                cause="排队流程问题",
                reasoning="",
                upstream_chains=[
                    CausalityChain(
                        level=1,
                        effect="排队流程问题",
                        cause="排班管理不当",
                        reasoning=""
                    )
                ]
            )
        ]

        report = classifier.classify_report(chains)
        assert "total_chains" in report
        assert "category_distribution" in report
        assert "primary_category" in report
        assert report["total_chains"] == 2  # 原始链 + 上游链

    def test_get_category_distribution(self):
        """测试分类分布统计"""
        classifier = RootCauseClassifier()

        chains = [
            CausalityChain(level=0, effect="等待", cause="排队问题", reasoning=""),
            CausalityChain(level=0, effect="崩", cause="系统故障", reasoning=""),
            CausalityChain(level=0, effect="差", cause="态度问题", reasoning=""),
            CausalityChain(level=0, effect="乱", cause="管理混乱", reasoning=""),
        ]

        dist = classifier.get_category_distribution(chains)
        assert len(dist) >= 1
        assert all("count" in v for v in dist.values())
        assert all("percentage" in v for v in dist.values())

    def test_classified_cause_to_dict(self):
        """测试 ClassifiedCause 序列化"""
        classifier = RootCauseClassifier()

        chain = CausalityChain(level=0, effect="test", cause="test cause", reasoning="")
        result = classifier.classify_chain(chain)

        d = result.to_dict()
        assert "level" in d
        assert "effect" in d
        assert "cause" in d
        assert "category" in d
        assert "confidence" in d

    def test_infer_category_fallback(self):
        """测试无法匹配时的类别推断"""
        classifier = RootCauseClassifier()

        # 使用明确不匹配任何关键词的文本
        chain = CausalityChain(
            level=0,
            effect="some unknown effect",
            cause="some obscure cause",
            reasoning=""
        )
        result = classifier.classify_chain(chain)
        # 应该有一个默认类别
        assert result.category is not None
        assert isinstance(result.category, RootCauseCategory)


class TestPriorityAssigner:
    """PriorityAssigner 单元测试"""

    def test_assign_high_priority_safety(self):
        """测试高优先级-安全问题"""
        assigner = PriorityAssigner()

        chain = CausalityChain(
            level=0,
            effect="患者在医院发生安全事故",
            cause="安全管理存在严重隐患",
            reasoning=""
        )
        classifier = RootCauseClassifier()
        classified = classifier.classify_chain(chain)

        priority = assigner.assign_priority(classified)
        assert priority == PriorityLevel.HIGH

    def test_assign_high_priority_system(self):
        """测试高优先级-系统故障"""
        assigner = PriorityAssigner()

        chain = CausalityChain(
            level=0,
            effect="HIS系统全面崩溃",
            cause="服务器宕机",
            reasoning=""
        )
        classifier = RootCauseClassifier()
        classified = classifier.classify_chain(chain)

        priority = assigner.assign_priority(classified)
        assert priority == PriorityLevel.HIGH

    def test_assign_medium_priority(self):
        """测试中等优先级"""
        assigner = PriorityAssigner()

        chain = CausalityChain(
            level=1,
            effect="流程有些问题",
            cause="某个中间原因",
            reasoning=""
        )
        classifier = RootCauseClassifier()
        classified = classifier.classify_chain(chain)

        priority = assigner.assign_priority(classified)
        assert priority == PriorityLevel.MEDIUM

    def test_assign_low_priority(self):
        """测试低优先级"""
        assigner = PriorityAssigner()

        chain = CausalityChain(
            level=0,
            effect="不太重要的问题",
            cause="轻微的服务瑕疵",
            reasoning=""
        )
        classifier = RootCauseClassifier()
        classified = classifier.classify_chain(chain)
        # 低置信度的情况
        classified.confidence = 0.3

        priority = assigner.assign_priority(classified)
        assert priority == PriorityLevel.LOW

    def test_assign_priorities_batch(self):
        """测试批量优先级分配"""
        assigner = PriorityAssigner()
        classifier = RootCauseClassifier()

        chains = [
            CausalityChain(level=0, effect="安全", cause="事故", reasoning=""),
            CausalityChain(level=0, effect="一般", cause="流程", reasoning=""),
        ]

        classified = classifier.classify_chains(chains)
        results = assigner.assign_priorities(classified)

        assert len(results) == 2
        assert all(isinstance(r[0], ClassifiedCause) for r in results)
        assert all(isinstance(r[1], PriorityLevel) for r in results)

    def test_get_priority_stats(self):
        """测试优先级统计"""
        assigner = PriorityAssigner()
        classifier = RootCauseClassifier()

        chains = [
            CausalityChain(level=0, effect="事故", cause="安全", reasoning=""),
            CausalityChain(level=0, effect="流程", cause="排队", reasoning=""),
            CausalityChain(level=0, effect="态度", cause="服务", reasoning=""),
        ]

        classified = classifier.classify_chains(chains)
        stats = assigner.get_priority_stats(classified)

        assert "high" in stats
        assert "medium" in stats
        assert "low" in stats
        assert stats["high"]["count"] >= 1


class TestClassifiedCause:
    """ClassifiedCause 单元测试"""

    def test_to_dict_structure(self):
        """测试 to_dict 返回正确结构"""
        chain = CausalityChain(
            level=0,
            effect="test effect",
            cause="test cause",
            reasoning="test reasoning"
        )

        from src.taxonomy import SUBTYPE_MAPPING

        cc = ClassifiedCause(
            chain=chain,
            category=RootCauseCategory.PROCESS,
            subtype=None,
            confidence=0.8,
            matched_keywords=["test"]
        )

        d = cc.to_dict()
        assert d["level"] == 0
        assert d["effect"] == "test effect"
        assert d["cause"] == "test cause"
        assert d["reasoning"] == "test reasoning"
        assert d["category"] == "process"
        assert d["category_label"] == "流程问题"
        assert d["confidence"] == 0.8
        assert d["matched_keywords"] == ["test"]
        assert d["subtype"] is None

    def test_to_dict_with_subtype(self):
        """测试带子类型的 to_dict"""
        chain = CausalityChain(
            level=0,
            effect="test",
            cause="test",
            reasoning=""
        )

        subtype = SUBTYPE_MAPPING["appointment"]
        cc = ClassifiedCause(
            chain=chain,
            category=RootCauseCategory.PROCESS,
            subtype=subtype,
            confidence=0.9,
            matched_keywords=["预约"]
        )

        d = cc.to_dict()
        assert d["subtype"] is not None
        assert d["subtype"]["code"] == "P001"
        assert d["subtype"]["name"] == "预约流程"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
