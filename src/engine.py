"""主分析引擎模块 - 整合数据加载→预处理→因果推理→分类→报告生成的全流程"""

from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Protocol

from src.classifier import (
    ClassifiedCause,
    PriorityAssigner,
    PriorityLevel,
    RootCauseClassifier,
)
from src.loaders import DataSourceFactory
from src.logger import get_logger
from src.models import Complaint
from src.preprocessor import ComplaintPreprocessor
from src.reasoning import CausalityChain, ChainOfThoughtEngine
from src.reporter import Recommendation, ReportGenerator, ReverseReport

logger = get_logger()


class ProgressCallback(Protocol):
    """进度回调协议"""

    def __call__(self, current: int, total: int, message: str) -> None:
        """进度回调

        Args:
            current: 当前进度
            total: 总数
            message: 进度消息
        """
        ...


@dataclass
class AnalysisResult:
    """单条投诉分析结果

    属性:
        complaint: 原始投诉对象
        report: 生成的反向报告
        success: 是否成功
        error: 错误信息（如果失败）
        chains: 因果链列表
        classified_causes: 已分类根因列表
    """
    complaint: Complaint
    report: ReverseReport | None = None
    success: bool = False
    error: str | None = None
    chains: list[CausalityChain] = field(default_factory=list)
    classified_causes: list[ClassifiedCause] = field(default_factory=list)


@dataclass
class AnalysisStatistics:
    """分析统计信息

    属性:
        total_complaints: 总投诉数
        successful_complaints: 成功分析的投诉数
        failed_complaints: 失败的投诉数
        total_chains: 总因果链数
        category_distribution: 根因分类分布
        priority_distribution: 优先级分布
        department_distribution: 科室分布
        analysis_time_seconds: 分析耗时（秒）
    """
    total_complaints: int = 0
    successful_complaints: int = 0
    failed_complaints: int = 0
    total_chains: int = 0
    category_distribution: dict[str, dict[str, Any]] = field(default_factory=dict)
    priority_distribution: dict[str, int] = field(default_factory=dict)
    department_distribution: dict[str, int] = field(default_factory=dict)
    analysis_time_seconds: float = 0.0

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "total_complaints": self.total_complaints,
            "successful_complaints": self.successful_complaints,
            "failed_complaints": self.failed_complaints,
            "success_rate": (
                round(self.successful_complaints / self.total_complaints * 100, 2)
                if self.total_complaints > 0 else 0
            ),
            "total_chains": self.total_chains,
            "category_distribution": self.category_distribution,
            "priority_distribution": self.priority_distribution,
            "department_distribution": self.department_distribution,
            "analysis_time_seconds": round(self.analysis_time_seconds, 2)
        }


class ComplaintAnalysisEngine:
    """投诉分析引擎

    整合数据加载→预处理→因果推理→分类→报告生成的全流程。

    使用方式:
        engine = ComplaintAnalysisEngine()
        engine.load_complaints("data/sample_complaints.csv")
        results = engine.analyze()
        stats = engine.get_statistics()
    """

    def __init__(
        self,
        max_depth: int = 3,
        model: str | None = None,
        progress_callback: ProgressCallback | None = None,
        enable_fault_tolerance: bool = True,
        parallel: int = 1,
        cache_enabled: bool = True
    ):
        """初始化分析引擎

        Args:
            max_depth: 因果链最大追溯层数，默认3层
            model: 使用的LLM模型名称（默认从环境变量读取）
            progress_callback: 进度回调函数
            enable_fault_tolerance: 是否启用容错模式（单条失败不影响整体）
            parallel: 并发处理数量，默认1（串行处理）
            cache_enabled: 是否启用缓存
        """
        self.max_depth = max_depth
        self.model = model
        self.progress_callback = progress_callback
        self.enable_fault_tolerance = enable_fault_tolerance
        self.parallel = max(1, parallel)
        self.cache_enabled = cache_enabled

        # 初始化各模块组件
        self.preprocessor = ComplaintPreprocessor()
        self.reasoning_engine = ChainOfThoughtEngine(
            max_depth=max_depth,
            model=model,
            cache_enabled=cache_enabled
        )
        self.classifier = RootCauseClassifier()
        self.priority_assigner = PriorityAssigner()
        self.report_generator = ReportGenerator()

        # 数据存储
        self._complaints: list[Complaint] = []
        self._results: list[AnalysisResult] = []
        self._statistics: AnalysisStatistics | None = None
        self._analysis_start_time: datetime | None = None

    def load_complaints(self, file_path: str) -> int:
        """加载投诉数据

        Args:
            file_path: 数据文件路径（支持CSV/Excel）

        Returns:
            加载的投诉数量

        Raises:
            DataLoadError: 文件加载失败
        """
        try:
            self._complaints = DataSourceFactory.load(file_path)
            return len(self._complaints)
        except Exception as e:
            raise DataLoadError(f"加载投诉数据失败: {str(e)}") from e

    def analyze(
        self,
        complaints: list[Complaint] | None = None,
        return_on_first_error: bool = False
    ) -> list[AnalysisResult]:
        """执行全流程分析

        Args:
            complaints: 要分析的投诉列表（如果为None，使用已加载的投诉）
            return_on_first_error: 是否在遇到第一个错误时返回（仅在容错关闭时生效）

        Returns:
            分析结果列表
        """
        if complaints is None:
            complaints = self._complaints

        if not complaints:
            logger.warning("没有投诉数据可分析")
            return []

        logger.info(f"开始批量分析，共 {len(complaints)} 条投诉，parallel={self.parallel}")

        self._results = []
        self._analysis_start_time = datetime.now()

        total = len(complaints)

        # 调用进度回调：开始
        if self.progress_callback:
            self.progress_callback(0, total, "开始分析...")

        # 如果 parallel > 1，使用并发处理
        if self.parallel > 1:
            self._results = self._analyze_parallel(complaints, total)
        else:
            for i, complaint in enumerate(complaints):
                try:
                    result = self._analyze_single_with_error_handling(complaint)
                    self._results.append(result)

                    # 调用进度回调：进度
                    if self.progress_callback:
                        status = "成功" if result.success else f"失败: {result.error}"
                        self.progress_callback(i + 1, total, f"分析投诉 {complaint.id}: {status}")

                    # 如果不是容错模式且遇到错误，则快速返回
                    if not self.enable_fault_tolerance and return_on_first_error and not result.success:
                        break

                except Exception as e:
                    # 捕获意外的严重错误
                    logger.error(f"分析投诉 {complaint.id} 时发生意外错误: {str(e)}", exc_info=True)
                    error_result = AnalysisResult(
                        complaint=complaint,
                        success=False,
                        error=f"Unexpected error: {str(e)}"
                    )
                    self._results.append(error_result)

                    if self.progress_callback:
                        self.progress_callback(i + 1, total, f"分析投诉 {complaint.id}: 严重错误")

                    if not self.enable_fault_tolerance and return_on_first_error:
                        break

        # 调用进度回调：完成
        if self.progress_callback:
            self.progress_callback(total, total, "分析完成")

        # 计算统计信息
        self._calculate_statistics()

        return self._results

    def _analyze_parallel(
        self,
        complaints: list[Complaint],
        total: int
    ) -> list[AnalysisResult]:
        """并发执行批量分析

        Args:
            complaints: 投诉列表
            total: 总数

        Returns:
            分析结果列表
        """
        results: list[AnalysisResult] = []
        results_lock = __import__("threading").Lock()
        completed_count = 0

        def worker(complaint: Complaint) -> AnalysisResult:
            nonlocal completed_count
            result = self._analyze_single_with_error_handling(complaint)
            with results_lock:
                completed_count += 1
                if self.progress_callback:
                    status = "成功" if result.success else f"失败: {result.error}"
                    self.progress_callback(completed_count, total, f"分析投诉 {complaint.id}: {status}")
            return result

        with ThreadPoolExecutor(max_workers=self.parallel) as executor:
            futures = list(executor.map(worker, complaints))
            results = list(futures)

        return results

    def _analyze_single_with_error_handling(self, complaint: Complaint) -> AnalysisResult:
        """使用错误处理分析单条投诉

        Args:
            complaint: 投诉对象

        Returns:
            分析结果
        """
        try:
            return self.analyze_single(complaint)
        except Exception as e:
            return AnalysisResult(
                complaint=complaint,
                success=False,
                error=str(e)
            )

    def analyze_single(self, complaint: Complaint) -> AnalysisResult:
        """分析单条投诉

        Args:
            complaint: 投诉对象

        Returns:
            分析结果

        Raises:
            AnalysisError: 分析过程出错
        """
        try:
            logger.debug(f"开始分析投诉: {complaint.id}")

            # Step 1: 预处理
            self.preprocessor.preprocess(complaint)
            logger.debug(f"投诉 {complaint.id} 预处理完成")

            # Step 2: 因果链推理
            chains = self.reasoning_engine.trace(
                complaint_text=complaint.content,
                department=complaint.department
            )
            logger.debug(f"投诉 {complaint.id} 因果链推理完成，共 {len(chains)} 条链")

            # Step 3: 根因分类
            classified_causes = []
            for chain in chains:
                classified = self._classify_chain_recursive(chain)
                classified_causes.extend(classified)
            logger.debug(f"投诉 {complaint.id} 根因分类完成，共 {len(classified_causes)} 个根因")

            # Step 4: 生成建议
            recommendations = self._generate_recommendations(classified_causes)
            logger.debug(f"投诉 {complaint.id} 生成 {len(recommendations)} 条建议")

            # Step 5: 生成报告
            report = self.report_generator.generate(
                complaint=complaint,
                chains=chains,
                classified_causes=classified_causes,
                recommendations=recommendations
            )
            logger.debug(f"投诉 {complaint.id} 报告生成完成")

            return AnalysisResult(
                complaint=complaint,
                report=report,
                success=True,
                chains=chains,
                classified_causes=classified_causes
            )

        except Exception as e:
            logger.error(f"分析投诉 {complaint.id} 失败: {str(e)}", exc_info=True)
            raise AnalysisError(f"分析投诉 {complaint.id} 失败: {str(e)}") from e

    def _classify_chain_recursive(
        self,
        chain: CausalityChain
    ) -> list[ClassifiedCause]:
        """递归分类因果链及其上游链

        Args:
            chain: 因果链

        Returns:
            分类结果列表
        """
        classified = [self.classifier.classify_chain(chain)]

        for upstream in chain.upstream_chains:
            classified.extend(self._classify_chain_recursive(upstream))

        return classified

    def _generate_recommendations(
        self,
        classified_causes: list[ClassifiedCause]
    ) -> list[Recommendation]:
        """根据分类结果生成处理建议

        Args:
            classified_causes: 已分类的根因列表

        Returns:
            建议列表
        """
        recommendations = []

        # 按类别分组
        categorized: dict[str, list[ClassifiedCause]] = {}
        for cause in classified_causes:
            cat_key = cause.category.value
            if cat_key not in categorized:
                categorized[cat_key] = []
            categorized[cat_key].append(cause)

        # 为每个类别生成建议
        suggestion_templates = {
            "process": "优化{department}相关流程，建议进行流程梳理和再造",
            "system": "检查相关系统（HIS/LIS/PACS等），确保系统稳定运行",
            "personnel": "加强人员培训，特别是服务意识和沟通技巧",
            "management": "完善管理制度，加强监督考核"
        }

        for cat_key, causes in categorized.items():
            if not causes:
                continue

            # 获取优先级
            priorities = self.priority_assigner.assign_priorities(causes)
            high_priority_count = sum(
                1 for _, p in priorities if p == PriorityLevel.HIGH
            )

            # 基础建议
            template = suggestion_templates.get(cat_key, "进行针对性改进")
            suggestion = template.format(department=causes[0].chain.cause[:10])

            # 优先级
            priority = PriorityLevel.HIGH if high_priority_count > 0 else PriorityLevel.MEDIUM

            # 原因说明
            root_causes = [c.chain.cause for c in causes[:3]]
            reason = f"发现{len(causes)}个相关问题: {', '.join(root_causes)}"

            recommendations.append(Recommendation(
                category=cat_key,
                priority=priority,
                suggestion=suggestion,
                reason=reason
            ))

        return recommendations

    def get_statistics(self) -> AnalysisStatistics:
        """获取分析统计信息

        Returns:
            统计信息对象
        """
        if self._statistics is None:
            self._calculate_statistics()
        return self._statistics or AnalysisStatistics()

    def _calculate_statistics(self) -> None:
        """计算统计信息"""
        stats = AnalysisStatistics()
        stats.total_complaints = len(self._results)

        successful_results = [r for r in self._results if r.success]
        stats.successful_complaints = len(successful_results)
        stats.failed_complaints = stats.total_complaints - stats.successful_complaints

        # 计算分析耗时
        if self._analysis_start_time:
            elapsed = (datetime.now() - self._analysis_start_time).total_seconds()
            stats.analysis_time_seconds = elapsed

        # 收集所有分类的因果链
        all_chains: list[CausalityChain] = []
        all_classified: list[ClassifiedCause] = []

        for result in successful_results:
            # 科室分布
            dept = result.complaint.department
            stats.department_distribution[dept] = (
                stats.department_distribution.get(dept, 0) + 1
            )

            # 收集因果链
            all_chains.extend(result.chains)

            # 收集分类结果
            all_classified.extend(result.classified_causes)

        # 统计因果链数量
        def count_chains(chains: list[CausalityChain]) -> int:
            count = len(chains)
            for chain in chains:
                count += count_chains(chain.upstream_chains)
            return count

        stats.total_chains = count_chains(all_chains)

        # 分类分布
        category_counts: dict[str, int] = {}
        for cause in all_classified:
            cat_key = cause.category.value
            category_counts[cat_key] = category_counts.get(cat_key, 0) + 1

        total_classified = len(all_classified) if all_classified else 1
        stats.category_distribution = {
            k: {
                "count": v,
                "percentage": round(v / total_classified * 100, 2)
            }
            for k, v in category_counts.items()
        }

        # 优先级分布
        priority_counts: dict[str, int] = {"high": 0, "medium": 0, "low": 0}
        for cause in all_classified:
            priority = self.priority_assigner.assign_priority(cause)
            priority_counts[priority.value] = priority_counts.get(priority.value, 0) + 1

        stats.priority_distribution = priority_counts

        self._statistics = stats

    def get_results(self) -> list[AnalysisResult]:
        """获取分析结果

        Returns:
            分析结果列表
        """
        return self._results

    def get_complaints(self) -> list[Complaint]:
        """获取已加载的投诉列表

        Returns:
            投诉列表
        """
        return self._complaints


class AnalysisError(Exception):
    """分析过程出错异常"""
    pass


class DataLoadError(Exception):
    """数据加载出错异常"""
    pass


class LLMError(Exception):
    """LLM调用出错异常"""
    pass
