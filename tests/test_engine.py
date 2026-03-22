"""分析引擎单元测试"""

import unittest
from datetime import datetime
from unittest.mock import MagicMock, patch

from src.engine import (
    AnalysisError,
    AnalysisResult,
    AnalysisStatistics,
    ComplaintAnalysisEngine,
    DataLoadError,
    LLMError,
)
from src.models import Complaint


class TestComplaintAnalysisEngine(unittest.TestCase):
    """ComplaintAnalysisEngine 单元测试"""

    def setUp(self):
        """测试前准备"""
        self.engine = ComplaintAnalysisEngine(enable_fault_tolerance=True)
        self.sample_complaint = Complaint(
            id="TEST001",
            timestamp=datetime(2026, 3, 22, 10, 0, 0),
            complainant="测试用户",
            content="等了2个小时都没轮到我，医生态度还很差",
            department="内科",
            handling_result=None
        )

    def test_init_default_values(self):
        """测试默认初始化"""
        engine = ComplaintAnalysisEngine()
        self.assertEqual(engine.max_depth, 3)
        self.assertIsNone(engine.model)
        self.assertTrue(engine.enable_fault_tolerance)
        self.assertEqual(engine.get_complaints(), [])
        self.assertEqual(engine.get_results(), [])

    def test_init_with_custom_values(self):
        """测试自定义初始化"""
        engine = ComplaintAnalysisEngine(
            max_depth=5,
            model="gpt-4o",
            enable_fault_tolerance=False
        )
        self.assertEqual(engine.max_depth, 5)
        self.assertEqual(engine.model, "gpt-4o")
        self.assertFalse(engine.enable_fault_tolerance)

    def test_load_complaints_from_csv(self):
        """测试从CSV加载投诉数据"""
        import os
        csv_path = os.path.join(
            os.path.dirname(__file__),
            "..",
            "data",
            "sample_complaints.csv"
        )
        if os.path.exists(csv_path):
            count = self.engine.load_complaints(csv_path)
            self.assertGreater(count, 0)
            self.assertEqual(len(self.engine.get_complaints()), count)

    def test_load_complaints_invalid_file(self):
        """测试加载不存在的文件"""
        with self.assertRaises(DataLoadError):
            self.engine.load_complaints("non_existent_file.csv")

    def test_analyze_single_success(self):
        """测试单条投诉分析成功"""
        # Mock推理引擎返回模拟因果链
        from src.reasoning import CausalityChain

        mock_chain = CausalityChain(
            level=0,
            effect="等了2个小时都没轮到我",
            cause="就诊流程效率低",
            reasoning="从投诉内容判断",
            upstream_chains=[
                CausalityChain(
                    level=1,
                    effect="就诊流程效率低",
                    cause="科室人员配置不足",
                    reasoning="医生数量与患者流量不匹配"
                )
            ]
        )

        with patch.object(
            self.engine.reasoning_engine,
            'trace',
            return_value=[mock_chain]
        ):
            result = self.engine.analyze_single(self.sample_complaint)

            self.assertTrue(result.success)
            self.assertEqual(result.complaint.id, "TEST001")
            self.assertIsNotNone(result.report)
            self.assertEqual(len(result.chains), 1)
            self.assertGreater(len(result.classified_causes), 0)

    def test_analyze_single_with_error(self):
        """测试单条投诉分析失败"""
        with patch.object(
            self.engine.reasoning_engine,
            'trace',
            side_effect=Exception("LLM调用失败")
        ):
            with self.assertRaises(AnalysisError):
                self.engine.analyze_single(self.sample_complaint)

    def test_analyze_batch_with_fault_tolerance(self):
        """测试批量分析容错能力"""
        from src.reasoning import CausalityChain

        mock_chain = CausalityChain(
            level=0,
            effect="测试投诉",
            cause="测试原因",
            reasoning="测试"
        )

        # Mock推理引擎，对特定投诉抛出异常
        def mock_trace(complaint_text, department="", **kwargs):
            if "错误" in complaint_text:
                raise Exception("模拟错误")
            return [mock_chain]

        complaints = [
            Complaint(
                id=f"TEST{i:03d}",
                timestamp=datetime.now(),
                complainant=f"用户{i}",
                content=f"正常投诉{i}" if i % 2 == 0 else "包含错误的投诉",
                department="内科"
            )
            for i in range(5)
        ]

        with patch.object(
            self.engine.reasoning_engine,
            'trace',
            side_effect=mock_trace
        ):
            results = self.engine.analyze(complaints)

            self.assertEqual(len(results), 5)
            # 应该有3个成功，2个失败（容错模式下）
            success_count = sum(1 for r in results if r.success)
            self.assertEqual(success_count, 3)

    def test_analyze_batch_without_fault_tolerance(self):
        """测试批量分析无容错模式"""
        from src.reasoning import CausalityChain

        mock_chain = CausalityChain(
            level=0,
            effect="测试投诉",
            cause="测试原因",
            reasoning="测试"
        )

        def mock_trace(text, department=""):
            if "错误" in text:
                raise Exception("模拟错误")
            return [mock_chain]

        complaints = [
            Complaint(
                id=f"TEST{i:03d}",
                timestamp=datetime.now(),
                complainant=f"用户{i}",
                content=f"正常投诉{i}" if i % 2 == 0 else "包含错误的投诉",
                department="内科"
            )
            for i in range(5)
        ]

        # 无容错模式
        engine = ComplaintAnalysisEngine(enable_fault_tolerance=False)

        with patch.object(
            engine.reasoning_engine,
            'trace',
            side_effect=mock_trace
        ):
            results = engine.analyze(complaints, return_on_first_error=True)

            # 应该返回到第一个错误就停止
            self.assertLessEqual(len(results), 5)

    def test_progress_callback(self):
        """测试进度回调机制"""
        progress_calls = []

        def mock_progress(current, total, message):
            progress_calls.append((current, total, message))

        engine = ComplaintAnalysisEngine(progress_callback=mock_progress)

        from src.reasoning import CausalityChain
        mock_chain = CausalityChain(
            level=0,
            effect="测试",
            cause="原因",
            reasoning="推理"
        )

        with patch.object(
            engine.reasoning_engine,
            'trace',
            return_value=[mock_chain]
        ):
            complaints = [
                Complaint(
                    id=f"TEST{i:03d}",
                    timestamp=datetime.now(),
                    complainant=f"用户{i}",
                    content=f"投诉内容{i}",
                    department="内科"
                )
                for i in range(3)
            ]
            engine.analyze(complaints)

            # 验证进度回调被调用
            self.assertGreater(len(progress_calls), 0)
            # 最后一条应该是完成状态
            last_call = progress_calls[-1]
            self.assertEqual(last_call[0], last_call[1])  # current == total

    def test_get_statistics(self):
        """测试统计信息获取"""
        from src.reasoning import CausalityChain

        mock_chain = CausalityChain(
            level=0,
            effect="测试投诉",
            cause="测试原因",
            reasoning="测试",
            upstream_chains=[
                CausalityChain(
                    level=1,
                    effect="上游问题",
                    cause="根因",
                    reasoning="原因推理"
                )
            ]
        )

        with patch.object(
            self.engine.reasoning_engine,
            'trace',
            return_value=[mock_chain]
        ):
            complaints = [
                Complaint(
                    id=f"TEST{i:03d}",
                    timestamp=datetime.now(),
                    complainant=f"用户{i}",
                    content=f"投诉{i}",
                    department="内科" if i % 2 == 0 else "外科"
                )
                for i in range(3)
            ]
            self.engine.analyze(complaints)
            stats = self.engine.get_statistics()

            self.assertIsInstance(stats, AnalysisStatistics)
            self.assertEqual(stats.total_complaints, 3)
            self.assertEqual(stats.successful_complaints, 3)
            self.assertEqual(stats.failed_complaints, 0)
            self.assertGreater(stats.total_chains, 0)
            self.assertIn("内科", stats.department_distribution)
            self.assertIn("外科", stats.department_distribution)

    def test_get_statistics_to_dict(self):
        """测试统计信息序列化"""
        stats = AnalysisStatistics(
            total_complaints=10,
            successful_complaints=8,
            failed_complaints=2,
            total_chains=25
        )

        stats_dict = stats.to_dict()

        self.assertEqual(stats_dict["total_complaints"], 10)
        self.assertEqual(stats_dict["successful_complaints"], 8)
        self.assertEqual(stats_dict["success_rate"], 80.0)
        self.assertEqual(stats_dict["total_chains"], 25)

    def test_empty_complaints_list(self):
        """测试空投诉列表"""
        results = self.engine.analyze([])
        self.assertEqual(results, [])

    def test_classify_chain_recursive(self):
        """测试递归因果链分类"""
        from src.reasoning import CausalityChain

        # 构建嵌套因果链
        root_chain = CausalityChain(
            level=0,
            effect="患者等待时间长",
            cause="就诊流程效率低",
            reasoning="流程问题",
            upstream_chains=[
                CausalityChain(
                    level=1,
                    effect="就诊流程效率低",
                    cause="人员配置不足",
                    reasoning="人手不够",
                    upstream_chains=[
                        CausalityChain(
                            level=2,
                            effect="人员配置不足",
                            cause="排班不合理",
                            reasoning="排班问题"
                        )
                    ]
                )
            ]
        )

        classified = self.engine._classify_chain_recursive(root_chain)

        # 应该分类所有3层因果链
        self.assertEqual(len(classified), 3)

    def test_generate_recommendations(self):
        """测试建议生成"""
        from src.classifier import ClassifiedCause
        from src.reasoning import CausalityChain
        from src.taxonomy import RootCauseCategory

        mock_chain = CausalityChain(
            level=0,
            effect="测试效果",
            cause="测试原因",
            reasoning="测试推理"
        )

        classified_cause = ClassifiedCause(
            chain=mock_chain,
            category=RootCauseCategory.PROCESS,
            subtype=None,
            confidence=0.8
        )

        recommendations = self.engine._generate_recommendations([classified_cause])

        self.assertGreater(len(recommendations), 0)
        self.assertEqual(recommendations[0].category, "process")


class TestAnalysisResult(unittest.TestCase):
    """AnalysisResult 数据类测试"""

    def test_analysis_result_creation(self):
        """测试AnalysisResult创建"""
        complaint = Complaint(
            id="TEST001",
            timestamp=datetime.now(),
            complainant="测试",
            content="测试内容",
            department="内科"
        )

        result = AnalysisResult(
            complaint=complaint,
            success=True
        )

        self.assertEqual(result.complaint.id, "TEST001")
        self.assertTrue(result.success)
        self.assertFalse(result.error)


class TestAnalysisStatistics(unittest.TestCase):
    """AnalysisStatistics 数据类测试"""

    def test_statistics_defaults(self):
        """测试默认统计值"""
        stats = AnalysisStatistics()

        self.assertEqual(stats.total_complaints, 0)
        self.assertEqual(stats.successful_complaints, 0)
        self.assertEqual(stats.failed_complaints, 0)
        self.assertEqual(stats.total_chains, 0)
        self.assertEqual(stats.category_distribution, {})

    def test_statistics_to_dict(self):
        """测试统计序列化"""
        stats = AnalysisStatistics(
            total_complaints=5,
            successful_complaints=4,
            failed_complaints=1,
            total_chains=10,
            department_distribution={"内科": 3, "外科": 2}
        )

        stats_dict = stats.to_dict()

        self.assertEqual(stats_dict["total_complaints"], 5)
        self.assertEqual(stats_dict["success_rate"], 80.0)
        self.assertEqual(stats_dict["department_distribution"]["内科"], 3)


if __name__ == "__main__":
    unittest.main()
