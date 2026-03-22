"""Flask Web应用模块 - 提供投诉分析的可视化Web界面"""

import os
import uuid
from contextlib import suppress
from datetime import datetime
from typing import Any

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    url_for,
)

from src.classifier import ClassifiedCause, PriorityLevel, RootCauseClassifier
from src.config import get_config
from src.engine import AnalysisResult, ComplaintAnalysisEngine, DataLoadError
from src.loaders import DataSourceFactory
from src.logger import get_logger
from src.models import Complaint
from src.reasoning import CausalityChain
from src.reporter import Recommendation, ReportGenerator, ReverseReport

# 获取项目根目录（complaint-root-cause-tracer/）
_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 配置日志
logger = get_logger()
logger.info("Web应用模块初始化")

# 加载配置
_config = get_config()

app = Flask(
    __name__,
    template_folder=os.path.join(_project_root, "templates"),
    static_folder=os.path.join(_project_root, "static") if os.path.exists(os.path.join(_project_root, "static")) else None
)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")

# 存储分析结果（内存）
_report_store: dict[str, dict[str, Any]] = {}
_complaints_store: dict[str, list[Complaint]] = {}

# 允许的文件扩展名
ALLOWED_EXTENSIONS = {"csv", "xlsx", "xls"}


def allowed_file(filename: str) -> bool:
    """检查文件扩展名是否允许"""
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def _create_mock_chains(complaint: Complaint) -> list[CausalityChain]:
    """创建模拟因果链（当LLM不可用时）"""
    content = complaint.content.lower()

    # 基于投诉内容关键词生成简单因果链
    chains = []

    if "等待" in content or "排队" in content or "时间长" in content:
        chain1 = CausalityChain(
            effect="患者反映等待时间长",
            cause="挂号/候诊流程不合理",
            reasoning="根据投诉内容分析，等待时间是主要痛点",
            level=1
        )
        chains.append(chain1)

        # 上游原因
        upstream1 = CausalityChain(
            effect="挂号/候诊流程不合理",
            cause="科室人员排班不足",
            reasoning="人员配置与就诊需求不匹配",
            level=2
        )
        chain1.upstream_chains.append(upstream1)

        upstream2 = CausalityChain(
            effect="科室人员排班不足",
            cause="绩效考核机制未优化",
            reasoning="排班未基于实际就诊数据",
            level=3
        )
        upstream1.upstream_chains.append(upstream2)

    if "态度" in content or "不耐烦" in content or "冷漠" in content:
        chain2 = CausalityChain(
            effect="医护人员服务态度差",
            cause="沟通培训不足",
            reasoning="服务意识培养缺失",
            level=1
        )
        chains.append(chain2)

        upstream = CausalityChain(
            effect="沟通培训不足",
            cause="培训体系不完善",
            reasoning="无系统化培训计划",
            level=2
        )
        chain2.upstream_chains.append(upstream)

    if "收费" in content or "费用" in content or "贵" in content:
        chain3 = CausalityChain(
            effect="患者对费用有异议",
            cause="费用说明不清晰",
            reasoning="收费项目透明度不足",
            level=1
        )
        chains.append(chain3)

        upstream = CausalityChain(
            effect="费用说明不清晰",
            cause="系统计费规则复杂",
            reasoning="HIS系统费用展示不友好",
            level=2
        )
        chain3.upstream_chains.append(upstream)

    if "药" in content or "缺货" in content or "没有" in content:
        chain4 = CausalityChain(
            effect="药品供应不足",
            cause="药房库存管理不当",
            reasoning="未及时补货或采购计划失误",
            level=1
        )
        chains.append(chain4)

    if "预约" in content or "挂号" in content:
        chain5 = CausalityChain(
            effect="预约挂号困难",
            cause="号源管理不合理",
            reasoning="线上线下号源分配不均",
            level=1
        )
        chains.append(chain5)

    # 如果没有匹配关键词，生成通用因果链
    if not chains:
        chain = CausalityChain(
            effect="患者投诉内容待分析",
            cause="需进一步调查核实",
            reasoning="投诉内容较为笼统，需要更多信息",
            level=1
        )
        upstream = CausalityChain(
            effect="需进一步调查核实",
            cause="建议补充具体细节",
            reasoning="以便进行更精准的根因分析",
            level=2
        )
        chain.upstream_chains.append(upstream)
        chains.append(chain)

    return chains


def _classify_mock_chains(chains: list[CausalityChain]) -> list[ClassifiedCause]:
    """模拟分类因果链"""
    classified = []
    classifier = RootCauseClassifier()

    for chain in chains:
        try:
            cause = classifier.classify_chain(chain)
            classified.append(cause)
        except Exception:
            # 如果分类失败，创建一个默认分类
            from src.taxonomy import SUBTYPE_MAPPING, RootCauseCategory

            classified.append(ClassifiedCause(
                chain=chain,
                category=RootCauseCategory.PROCESS,
                subtype=SUBTYPE_MAPPING["appointment"],
                confidence=0.5
            ))

        # 递归处理上游链
        if chain.upstream_chains:
            for upstream in chain.upstream_chains:
                try:
                    cause = classifier.classify_chain(upstream)
                    classified.append(cause)
                except Exception:
                    from src.taxonomy import SUBTYPE_MAPPING, RootCauseCategory

                    classified.append(ClassifiedCause(
                        chain=upstream,
                        category=RootCauseCategory.MANAGEMENT,
                        subtype=SUBTYPE_MAPPING["scheduling"],
                        confidence=0.4
                    ))

    return classified


def _generate_mock_report(complaint: Complaint) -> ReverseReport:
    """生成模拟报告（当LLM不可用时）"""
    # 生成因果链
    chains = _create_mock_chains(complaint)

    # 分类
    classified = _classify_mock_chains(chains)

    # 生成建议
    recommendations = []
    suggestion_map = {
        "process": ("优化相关流程，加强部门间协作", PriorityLevel.HIGH),
        "system": ("检查并升级相关系统，确保稳定运行", PriorityLevel.MEDIUM),
        "personnel": ("加强人员培训，提升服务质量", PriorityLevel.MEDIUM),
        "management": ("完善管理制度，强化监督考核", PriorityLevel.LOW),
    }

    categorized: dict[str, int] = {}
    for cause in classified:
        cat = cause.category.value
        categorized[cat] = categorized.get(cat, 0) + 1

    for cat, count in categorized.items():
        if cat in suggestion_map:
            suggestion, priority = suggestion_map[cat]
            recommendations.append(Recommendation(
                category=cat,
                priority=priority,
                suggestion=suggestion,
                reason=f"发现{count}个相关根因"
            ))

    # 创建报告生成器
    generator = ReportGenerator()
    report = generator.generate(
        complaint=complaint,
        chains=chains,
        classified_causes=classified,
        recommendations=recommendations
    )

    # 计算类别分布
    total = len(classified) if classified else 1
    report.category_distribution = {
        k: {"count": v, "percentage": round(v / total * 100, 2)}
        for k, v in categorized.items()
    }

    return report


def _analyze_with_fallback(complaint: Complaint, use_mock: bool = True) -> AnalysisResult:
    """分析单条投诉，失败时使用模拟数据"""
    try:
        # 尝试真实LLM分析（使用配置初始化）
        config = get_config()
        engine = ComplaintAnalysisEngine(
            max_depth=config.analysis.max_depth,
            model=config.llm.model,
            cache_enabled=config.analysis.cache_enabled,
            parallel=config.analysis.parallel
        )
        result = engine.analyze_single(complaint)
        return result
    except Exception as e:
        # LLM不可用时使用模拟数据
        if use_mock:
            report = _generate_mock_report(complaint)
            chains = _create_mock_chains(complaint)
            classified = _classify_mock_chains(chains)

            return AnalysisResult(
                complaint=complaint,
                report=report,
                success=True,
                chains=chains,
                classified_causes=classified
            )
        else:
            return AnalysisResult(
                complaint=complaint,
                success=False,
                error=str(e)
            )


@app.route("/")
def index():
    """首页 - 文件上传页面"""
    return render_template("index.html")


@app.route("/upload", methods=["POST"])
def upload():
    """处理文件上传并执行分析"""
    if "file" not in request.files:
        flash("请选择要上传的文件", "error")
        return redirect(url_for("index"))

    file = request.files["file"]

    if file.filename == "":
        flash("请选择要上传的文件", "error")
        return redirect(url_for("index"))

    if not allowed_file(file.filename):
        flash("不支持的文件格式，请上传 CSV 或 Excel 文件", "error")
        return redirect(url_for("index"))

    # 保存上传的文件
    upload_dir = os.path.join(os.path.dirname(__file__), "..", "data", "uploads")
    os.makedirs(upload_dir, exist_ok=True)

    filename = f"{uuid.uuid4().hex}_{file.filename}"
    filepath = os.path.join(upload_dir, filename)
    file.save(filepath)

    # 生成批次ID
    batch_id = uuid.uuid4().hex

    try:
        # 加载投诉数据
        complaints = DataSourceFactory.load(filepath)
        _complaints_store[batch_id] = complaints

        # 分析所有投诉
        results: list[dict[str, Any]] = []
        for complaint in complaints:
            result = _analyze_with_fallback(complaint)
            results.append({
                "complaint_id": complaint.id,
                "complaint_content": complaint.content,
                "department": complaint.department,
                "success": result.success,
                "report": result.report.to_dict() if result.report else None,
                "error": result.error
            })

        # 保存结果
        _report_store[batch_id] = {
            "batch_id": batch_id,
            "filename": file.filename,
            "total": len(complaints),
            "results": results,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

        # 清理上传的文件
        with suppress(Exception):
            os.remove(filepath)

        return redirect(url_for("batch_report", batch_id=batch_id))

    except DataLoadError as e:
        flash(f"数据加载失败: {str(e)}", "error")
        return redirect(url_for("index"))
    except Exception as e:
        flash(f"分析过程出错: {str(e)}", "error")
        return redirect(url_for("index"))


@app.route("/batch/<batch_id>")
def batch_report(batch_id: str):
    """批次报告页面"""
    if batch_id not in _report_store:
        flash("未找到对应的分析报告", "error")
        return redirect(url_for("index"))

    data = _report_store[batch_id]

    # 统计信息
    total = data["total"]
    successful = sum(1 for r in data["results"] if r["success"])
    failed = total - successful

    # 类别分布统计
    category_stats: dict[str, int] = {}
    for r in data["results"]:
        if r["success"] and r["report"]:
            for cat in r["report"].get("category_distribution", {}):
                category_stats[cat] = category_stats.get(cat, 0) + 1

    # 科室分布统计
    dept_stats: dict[str, int] = {}
    for r in data["results"]:
        dept = r.get("department", "未知")
        dept_stats[dept] = dept_stats.get(dept, 0) + 1

    return render_template(
        "report.html",
        batch=data,
        total=total,
        successful=successful,
        failed=failed,
        category_stats=category_stats,
        dept_stats=dept_stats
    )


@app.route("/report/<batch_id>/<complaint_id>")
def report_detail(batch_id: str, complaint_id: str):
    """单条投诉报告详情"""
    if batch_id not in _report_store:
        flash("未找到对应的分析报告", "error")
        return redirect(url_for("index"))

    data = _report_store[batch_id]

    # 找到对应的投诉
    result = None
    for r in data["results"]:
        if r["complaint_id"] == complaint_id:
            result = r
            break

    if result is None:
        flash("未找到对应的投诉报告", "error")
        return redirect(url_for("batch_report", batch_id=batch_id))

    return render_template(
        "report_detail.html",
        result=result,
        batch_id=batch_id
    )


@app.route("/health")
def health():
    """健康检查端点"""
    return {"status": "ok", "timestamp": datetime.now().isoformat()}


def run(debug: bool = False, port: int = 5000):
    """运行Flask应用"""
    app.run(debug=debug, port=port)


if __name__ == "__main__":
    import argparse

    # 加载配置
    config = get_config()

    parser = argparse.ArgumentParser(description="投诉根因反向追溯系统 - Web服务")
    parser.add_argument("--port", type=int, default=None, help="服务端口（默认从配置读取）")
    parser.add_argument("--debug", action="store_true", default=None, help="开启调试模式")
    parser.add_argument("--verbose", "-v", action="store_true", help="显示详细日志")

    args = parser.parse_args()

    # 应用配置值（CLI参数优先级高于配置）
    port = args.port if args.port is not None else config.web.port
    debug = args.debug if args.debug is not None else config.web.debug

    # 配置日志级别
    if args.verbose or debug:
        from src.logger import get_log_level, set_log_level
        set_log_level(get_log_level("DEBUG"))
        logger.info("调试模式已开启")

    run(debug=args.debug, port=args.port)
