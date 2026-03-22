"""命令行工具模块 - 提供CLI主入口支持"""

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

import click
from prompt_toolkit import ANSI, PromptSession
from prompt_toolkit.completion import WordCompleter
from prompt_toolkit.history import FileHistory
from prompt_toolkit.output import ColorDepth
from prompt_toolkit.styles import Style
from rich.console import Console
from rich.table import Table

# 导入项目模块
from src.config import get_config
from src.engine import AnalysisError, AnalysisResult, ComplaintAnalysisEngine
from src.logger import get_log_level, get_logger, set_log_level
from src.models import Complaint
from src.reporter import ReportGenerator

console = Console()
logger = get_logger()


class CLIOutput:
    """CLI输出格式化工具"""

    @staticmethod
    def print_banner():
        """打印横幅"""
        banner = """
╔══════════════════════════════════════════════════════════════╗
║          投诉根因反向追溯系统 (Complaint Root Cause Trace)     ║
║                                                              ║
║  用LLM从患者投诉文本向上游追溯问题根因，生成"投诉的投诉"      ║
╚══════════════════════════════════════════════════════════════╝
        """
        console.print(banner, style="bold cyan")

    @staticmethod
    def print_success(message: str):
        console.print(f"[green]✓[/green] {message}")

    @staticmethod
    def print_error(message: str):
        console.print(f"[red]✗[/red] {message}", style="red")

    @staticmethod
    def print_warning(message: str):
        console.print(f"[yellow]⚠[/yellow] {message}", style="yellow")

    @staticmethod
    def print_info(message: str):
        console.print(f"[blue]ℹ[/blue] {message}", style="blue")

    @staticmethod
    def print_result(result: AnalysisResult):
        """打印单条分析结果"""
        if result.success:
            console.print(f"\n[green]投诉 {result.complaint.id}[/green] 分析成功", style="bold")
            if result.report:
                console.print(f"  摘要: {result.report.get_summary()}")
        else:
            console.print(f"\n[red]投诉 {result.complaint.id}[/red] 分析失败: {result.error}", style="red")

    @staticmethod
    def print_statistics(stats):
        """打印统计信息"""
        console.print("\n[bold]分析统计[/bold]")
        console.print(f"  总投诉数: {stats.total_complaints}")
        console.print(f"  成功: [green]{stats.successful_complaints}[/green]")
        console.print(f"  失败: [red]{stats.failed_complaints}[/red]")
        if stats.total_complaints > 0:
            rate = stats.successful_complaints / stats.total_complaints * 100
            console.print(f"  成功率: {rate:.1f}%")
        console.print(f"  总因果链数: {stats.total_chains}")
        console.print(f"  分析耗时: {stats.analysis_time_seconds:.2f}秒")

        if stats.category_distribution:
            console.print("\n[bold]根因分类分布[/bold]")
            for cat, data in stats.category_distribution.items():
                console.print(f"  {cat}: {data['count']}条 ({data['percentage']}%)")

        if stats.department_distribution:
            console.print("\n[bold]科室分布[/bold]")
            for dept, count in sorted(stats.department_distribution.items(), key=lambda x: -x[1]):
                console.print(f"  {dept}: {count}条")


def progress_callback(current: int, total: int, message: str):
    """进度回调函数"""
    if total > 0:
        percent = current / total * 100
        console.print(f"  [{current}/{total}] {message} ({percent:.0f}%)")


@click.group()
@click.version_option(version="1.0.0", prog_name="complaint-root-cause-tracer")
def cli():
    """投诉根因反向追溯系统 - CLI工具

    用LLM从患者投诉文本向上游追溯问题根因，生成'投诉的投诉'反向报告。
    """
    pass


@cli.command()
@click.option(
    "--input", "-i",
    required=True,
    type=click.Path(exists=True),
    help="输入投诉数据文件路径（CSV/Excel格式）"
)
@click.option(
    "--output", "-o",
    type=click.Path(),
    help="输出报告目录路径（默认为output/）"
)
@click.option(
    "--format", "-f",
    type=click.Choice(["csv", "json", "html", "text"], case_sensitive=False),
    default=None,
    help="输出报告格式（默认json，可通过config.yaml配置）"
)
@click.option(
    "--model", "-m",
    type=click.Choice(["gpt-4o", "claude", "gpt-4o-mini", "claude-sonnet"], case_sensitive=False),
    help="使用的LLM模型（默认为环境变量配置）"
)
@click.option(
    "--max-depth",
    type=int,
    default=None,
    help="因果链最大追溯层数（默认3层，可通过config.yaml配置）"
)
@click.option(
    "--no-cache",
    is_flag=True,
    help="禁用缓存，强制重新调用LLM"
)
@click.option(
    "--parallel", "-p",
    type=int,
    default=None,
    help="并发处理数量（默认1，可通过config.yaml配置）"
)
@click.option(
    "--verbose", "-v",
    is_flag=True,
    help="显示详细日志"
)
def analyze(
    input: str,
    output: str | None,
    format: str | None,
    model: str | None,
    max_depth: int | None,
    no_cache: bool,
    parallel: int | None,
    verbose: bool
):
    """分析单个投诉数据文件"""
    # 加载配置
    config = get_config(
        model=model,
        max_depth=max_depth,
        cache_enabled=not no_cache,
        parallel=parallel,
        format=format,
        verbose=verbose
    )

    # 应用配置值（CLI参数优先级高于配置）
    if format is None:
        format = config.report.default_format
    if max_depth is None:
        max_depth = config.analysis.max_depth
    if parallel is None:
        parallel = config.analysis.parallel

    # 配置日志级别
    if verbose:
        set_log_level(get_log_level("DEBUG"))
        console.print("[dim]调试模式已开启[/dim]\n")

    logger.info(f"开始分析任务，输入文件: {input}")

    # 确定输出目录
    output_dir = Path("output") if output is None else Path(output)

    output_dir.mkdir(parents=True, exist_ok=True)

    # 检查输入文件
    input_path = Path(input)
    if not input_path.exists():
        CLIOutput.print_error(f"输入文件不存在: {input}")
        sys.exit(1)

    console.print(f"[bold]输入文件:[/bold] {input}")
    console.print(f"[bold]输出目录:[/bold] {output_dir}")
    console.print(f"[bold]输出格式:[/bold] {format}")
    console.print(f"[bold]最大追溯深度:[/bold] {max_depth}")
    console.print(f"[bold]缓存:[/bold] {'禁用' if no_cache else '启用'}")
    console.print(f"[bold]并发数:[/bold] {parallel}")
    if model:
        console.print(f"[bold]LLM模型:[/bold] {model}")
    console.print()

    try:
        # 初始化引擎
        engine = ComplaintAnalysisEngine(
            max_depth=max_depth,
            model=model,
            progress_callback=progress_callback if verbose else None,
            cache_enabled=not no_cache,
            parallel=parallel
        )

        # 加载数据
        console.print("[bold]加载投诉数据...[/bold]")
        count = engine.load_complaints(input)
        console.print(f"  成功加载 {count} 条投诉\n")

        if count == 0:
            CLIOutput.print_warning("没有找到投诉数据")
            sys.exit(0)

        # 执行分析
        console.print("[bold]开始分析...[/bold]\n")
        results = engine.analyze()

        # 打印统计
        stats = engine.get_statistics()
        CLIOutput.print_statistics(stats)

        # 保存报告
        console.print("\n[bold]保存报告...[/bold]")
        saved_count = 0
        report_generator = ReportGenerator()

        for result in results:
            if not result.success or not result.report:
                continue

            # 生成报告内容
            if format == "json":
                content = result.report.to_json()
                ext = "json"
            elif format == "html":
                content = report_generator.render(result.report, format="html")
                ext = "html"
            elif format == "text":
                content = report_generator.render(result.report, format="text")
                ext = "txt"
            elif format == "csv":
                # CSV格式：输出关键字段
                content = _result_to_csv_row(result)
                ext = "csv"
            else:
                content = result.report.to_json()
                ext = "json"

            # 保存文件
            filename = f"report_{result.complaint.id}.{ext}"
            filepath = output_dir / filename

            # 处理文件名中的非法字符
            filepath = filepath.parent / "".join(c for c in filepath.name if c not in '<>:"/\\|?*')
            filepath.write_text(content, encoding="utf-8")
            saved_count += 1

        CLIOutput.print_success(f"已保存 {saved_count} 份报告到 {output_dir}")

        # 保存汇总统计
        stats_file = output_dir / "statistics.json"
        stats_file.write_text(json.dumps(stats.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        CLIOutput.print_success(f"已保存统计信息到 {stats_file}")

    except AnalysisError as e:
        logger.error(f"分析错误: {str(e)}")
        CLIOutput.print_error(f"分析错误: {str(e)}")
        if verbose:
            console.print_exception()
        sys.exit(1)
    except Exception as e:
        logger.error(f"未知错误: {str(e)}", exc_info=verbose)
        CLIOutput.print_error(f"未知错误: {str(e)}")
        if verbose:
            console.print_exception()
        sys.exit(1)


@cli.command()
@click.option(
    "--input-dir", "-i",
    required=True,
    type=click.Path(exists=True),
    help="输入投诉数据目录（包含多个CSV/Excel文件）"
)
@click.option(
    "--output", "-o",
    type=click.Path(),
    help="输出报告目录路径（默认为output/）"
)
@click.option(
    "--format", "-f",
    type=click.Choice(["csv", "json", "html", "text"], case_sensitive=False),
    default=None,
    help="输出报告格式（默认json，可通过config.yaml配置）"
)
@click.option(
    "--model", "-m",
    type=click.Choice(["gpt-4o", "claude", "gpt-4o-mini", "claude-sonnet"], case_sensitive=False),
    help="使用的LLM模型"
)
@click.option(
    "--max-depth",
    type=int,
    default=None,
    help="因果链最大追溯层数（默认3层，可通过config.yaml配置）"
)
@click.option(
    "--no-cache",
    is_flag=True,
    help="禁用缓存，强制重新调用LLM"
)
@click.option(
    "--parallel", "-p",
    type=int,
    default=None,
    help="并发处理数量（默认1，可通过config.yaml配置）"
)
@click.option(
    "--verbose", "-v",
    is_flag=True,
    help="显示详细日志"
)
def batch(
    input_dir: str,
    output: str | None,
    format: str | None,
    model: str | None,
    max_depth: int | None,
    no_cache: bool,
    parallel: int | None,
    verbose: bool
):
    """批量分析多个投诉数据文件"""
    # 加载配置
    config = get_config(
        model=model,
        max_depth=max_depth,
        cache_enabled=not no_cache,
        parallel=parallel,
        format=format,
        verbose=verbose
    )

    # 应用配置值（CLI参数优先级高于配置）
    if format is None:
        format = config.report.default_format
    if max_depth is None:
        max_depth = config.analysis.max_depth
    if parallel is None:
        parallel = config.analysis.parallel

    # 配置日志级别
    if verbose:
        set_log_level(get_log_level("DEBUG"))

    CLIOutput.print_banner()
    console.print("[bold]批量分析模式[/bold]\n")

    logger.info(f"开始批量分析任务，输入目录: {input_dir}")

    # 确定输入目录和输出目录
    input_path = Path(input_dir)
    output_dir = Path("output") if output is None else Path(output)

    output_dir.mkdir(parents=True, exist_ok=True)

    # 查找所有支持的数据文件
    data_files: list[Path] = []
    for ext in ["*.csv", "*.xlsx", "*.xls"]:
        data_files.extend(input_path.glob(ext))

    if not data_files:
        CLIOutput.print_warning(f"在 {input_dir} 中没有找到数据文件")
        sys.exit(0)

    console.print(f"[bold]找到 {len(data_files)} 个数据文件[/bold]\n")

    # 批量处理
    total_results = 0
    total_success = 0
    total_failed = 0

    for file_path in data_files:
        console.print(f"\n[bold cyan]处理文件:[/bold cyan] {file_path.name}")

        try:
            engine = ComplaintAnalysisEngine(
                max_depth=max_depth,
                model=model,
                progress_callback=progress_callback if verbose else None,
                cache_enabled=not no_cache,
                parallel=parallel
            )

            count = engine.load_complaints(str(file_path))
            console.print(f"  加载 {count} 条投诉")

            results = engine.analyze()
            stats = engine.get_statistics()

            total_results += stats.total_complaints
            total_success += stats.successful_complaints
            total_failed += stats.failed_complaints

            # 保存报告
            report_generator = ReportGenerator()
            file_output_dir = output_dir / file_path.stem
            file_output_dir.mkdir(parents=True, exist_ok=True)

            saved_count = 0
            for result in results:
                if not result.success or not result.report:
                    continue

                if format == "json":
                    content = result.report.to_json()
                    ext = "json"
                elif format == "html":
                    content = report_generator.render(result.report, format="html")
                    ext = "html"
                elif format == "text":
                    content = report_generator.render(result.report, format="text")
                    ext = "txt"
                elif format == "csv":
                    content = _result_to_csv_row(result)
                    ext = "csv"
                else:
                    content = result.report.to_json()
                    ext = "json"

                filename = f"report_{result.complaint.id}.{ext}"
                filepath = file_output_dir / filename
                filepath = filepath.parent / "".join(c for c in filepath.name if c not in '<>:"/\\|?*')
                filepath.write_text(content, encoding="utf-8")
                saved_count += 1

            console.print(f"  [green]✓[/green] 成功 {stats.successful_complaints}, 失败 {stats.failed_complaints}, 保存 {saved_count} 份报告")

        except Exception as e:
            console.print(f"  [red]✗[/red] 处理失败: {str(e)}")
            if verbose:
                console.print_exception()

    # 打印汇总
    console.print("\n[bold]批量处理完成[/bold]")
    console.print(f"  总处理: {total_results} 条投诉")
    console.print(f"  成功: [green]{total_success}[/green]")
    console.print(f"  失败: [red]{total_failed}[/red]")


@cli.command()
@click.option(
    "--model", "-m",
    type=click.Choice(["gpt-4o", "claude", "gpt-4o-mini", "claude-sonnet"], case_sensitive=False),
    help="使用的LLM模型"
)
@click.option(
    "--max-depth",
    type=int,
    default=None,
    help="因果链最大追溯层数（默认3层，可通过config.yaml配置）"
)
def interactive(model: str | None, max_depth: int | None):
    """交互式分析模式 - 逐条输入投诉内容实时分析"""
    # 加载配置
    config = get_config(model=model, max_depth=max_depth)

    # 应用配置值
    if max_depth is None:
        max_depth = config.analysis.max_depth

    _run_interactive_mode(model, max_depth)


def _run_interactive_mode(model: str | None, max_depth: int):
    """使用 prompt_toolkit 的增强交互式分析模式"""

    CLIOutput.print_banner()
    console.print("[bold green]增强交互式分析模式[/bold green]")
    console.print("输入投诉内容进行实时分析，输入 'quit' 或 'exit' 退出\n")
    console.print(f"[dim]最大追溯深度: {max_depth}[/dim]")
    if model:
        console.print(f"[dim]LLM模型: {model}[/dim]\n")

    # 定义命令补全器
    commands = ["quit", "exit", "q", "history", "stats", "export", "help", "clear"]
    command_completer = WordCompleter(commands, ignore_case=True)

    # 创建提示符样式
    prompt_style = Style.from_dict({
        "pygments.prompt": "green bold",
        "pygments.literal.string": "cyan",
    })

    engine = ComplaintAnalysisEngine(
        max_depth=max_depth,
        model=model
    )

    report_generator = ReportGenerator()
    history: list[AnalysisResult] = []

    # 创建历史文件
    history_dir = Path("data")
    history_dir.mkdir(exist_ok=True)
    history_file = history_dir / ".interactive_history"

    try:
        session: Any = PromptSession(
            history=FileHistory(str(history_file)),
            completer=command_completer,
            style=prompt_style,
            color_depth=ColorDepth.DEPTH_8_BIT,
            multiline=False,
            message=ANSI("\n\033[1;32m投诉内容>\033[0m "),
        )

        while True:
            try:
                user_input = session.prompt().strip()

                if not user_input:
                    continue

                cmd_lower = user_input.lower()

                # 处理命令
                if cmd_lower in ["quit", "exit", "q"]:
                    console.print("\n[yellow]退出交互模式[/yellow]")
                    break

                if cmd_lower == "help":
                    _show_help()
                    continue

                if cmd_lower == "clear":
                    console.clear()
                    CLIOutput.print_banner()
                    continue

                if cmd_lower == "history":
                    _show_history_enhanced(history, console)
                    continue

                if cmd_lower == "stats":
                    _show_stats_enhanced(history, console, report_generator)
                    continue

                if cmd_lower.startswith("export"):
                    parts = user_input.split(maxsplit=1)
                    export_format = parts[1].strip() if len(parts) > 1 else "json"
                    _handle_export(history, export_format, console, report_generator)
                    continue

                # 分析投诉
                temp_complaint = Complaint(
                    id=f"interactive_{len(history) + 1}",
                    timestamp=datetime.now(),
                    complainant="交互输入",
                    content=user_input,
                    department="未知科室",
                    handling_result=""
                )

                console.print("\n[dim]分析中...[/dim]")
                try:
                    result = engine.analyze_single(temp_complaint)
                    history.append(result)

                    if result.success:
                        console.print("\n[bold green]分析结果:[/bold green]")
                        _print_report_enhanced(result, console, report_generator)
                    else:
                        console.print(f"\n[red]分析失败: {result.error}[/red]")

                except Exception as e:
                    console.print(f"\n[red]错误: {str(e)}[/red]")

            except KeyboardInterrupt:
                console.print("\n\n[yellow]退出交互模式[/yellow]")
                break
            except EOFError:
                console.print("\n\n[yellow]退出交互模式[/yellow]")
                break

    except Exception as e:
        # Fallback to basic mode if prompt_toolkit fails
        console.print(f"[yellow]增强模式初始化失败，使用基本模式: {e}[/yellow]")
        _basic_interactive_loop(engine, report_generator, history, console)


def _basic_interactive_loop(engine, report_generator, history, console):
    """基本交互循环（prompt_toolkit不可用时的降级方案）"""
    while True:
        try:
            user_input = console.input("[bold blue]投诉内容>[/bold blue] ").strip()

            if not user_input:
                continue

            if user_input.lower() in ["quit", "exit", "q"]:
                console.print("\n[yellow]退出交互模式[/yellow]")
                break

            if user_input.lower() == "history":
                _show_history(history)
                continue

            if user_input.lower() == "stats":
                _show_stats(history)
                continue

            temp_complaint = Complaint(
                id=f"temp_{len(history) + 1}",
                timestamp=datetime.now(),
                complainant="交互输入",
                content=user_input,
                department="未知科室",
                handling_result=""
            )

            with console.status("[bold green]分析中..."):
                try:
                    result = engine.analyze_single(temp_complaint)
                    history.append(result)

                    if result.success:
                        console.print("\n[bold green]分析结果:[/bold green]")
                        text_output = report_generator.render(result.report, format="text")
                        console.print(text_output)
                    else:
                        console.print(f"\n[red]分析失败: {result.error}[/red]")

                except Exception as e:
                    console.print(f"\n[red]错误: {str(e)}[/red]")

        except KeyboardInterrupt:
            console.print("\n\n[yellow]退出交互模式[/yellow]")
            break


def _result_to_csv_row(result: AnalysisResult) -> str:
    """将分析结果转换为CSV行"""
    if result.report:
        summary = result.report.get_summary()
        categories = "; ".join([
            f"{k}:{v['count']}" for k, v in result.report.category_distribution.items()
        ])
    else:
        summary = ""
        categories = ""

    return f'"{result.complaint.id}","{result.complaint.department}","{result.complaint.content[:50]}...","{summary}","{categories}","{result.success}"'


def _show_help():
    """显示帮助信息"""
    console.print("\n[bold]可用命令:[/bold]")
    console.print("  [cyan]quit/exit/q[/cyan]    - 退出交互模式")
    console.print("  [cyan]history[/cyan]        - 显示分析历史")
    console.print("  [cyan]stats[/cyan]          - 显示统计信息")
    console.print("  [cyan]export <format>[/cyan] - 导出报告 (format: json/csv/html/text)")
    console.print("  [cyan]clear[/cyan]          - 清屏")
    console.print("  [cyan]help[/cyan]           - 显示帮助\n")


def _show_history_enhanced(history: list[AnalysisResult], console: Console):
    """增强版历史显示"""
    if not history:
        console.print("[yellow]暂无分析历史[/yellow]")
        return

    table = Table(title="分析历史", show_header=True, header_style="bold magenta")
    table.add_column("序号", style="cyan", width=6)
    table.add_column("状态", width=8)
    table.add_column("投诉内容", width=60)
    table.add_column("科室", width=12)

    for i, result in enumerate(history, 1):
        status = "[green]成功[/green]" if result.success else "[red]失败[/red]"
        content_preview = result.complaint.content[:55] + "..." if len(result.complaint.content) > 55 else result.complaint.content
        table.add_row(str(i), status, content_preview, result.complaint.department)

    console.print(table)
    console.print()


def _show_stats_enhanced(history: list[AnalysisResult], console: Console, report_generator: ReportGenerator):
    """增强版统计信息显示"""
    if not history:
        console.print("[yellow]暂无数据[/yellow]")
        return

    successful = [r for r in history if r.success]
    failed = [r for r in history if not r.success]

    table = Table(title="统计信息", show_header=False, box=None)
    table.add_column("指标", style="cyan bold", width=20)
    table.add_column("数值", style="white", width=15)

    table.add_row("总分析数", str(len(history)))
    table.add_row("成功", f"[green]{len(successful)}[/green]")
    table.add_row("失败", f"[red]{len(failed)}[/red]")

    if successful:
        success_rate = len(successful) / len(history) * 100
        table.add_row("成功率", f"{success_rate:.1f}%")

        # 按科室统计
        dept_stats: dict = {}
        for r in successful:
            dept = r.complaint.department
            dept_stats[dept] = dept_stats.get(dept, 0) + 1

        if dept_stats:
            console.print("\n[bold]科室分布:[/bold]")
            for dept, count in sorted(dept_stats.items(), key=lambda x: -x[1]):
                console.print(f"  {dept}: [cyan]{count}[/cyan] 条")

    console.print()


def _handle_export(history: list[AnalysisResult], export_format: str, console: Console, report_generator: ReportGenerator):
    """处理导出请求"""
    if not history:
        console.print("[yellow]暂无数据可导出[/yellow]")
        return

    valid_formats = ["json", "csv", "html", "text"]
    if export_format not in valid_formats:
        console.print(f"[red]不支持的格式: {export_format}[/red]")
        console.print(f"支持的格式: {', '.join(valid_formats)}")
        return

    output_dir = Path("output")
    output_dir.mkdir(parents=True, exist_ok=True)

    successful = [r for r in history if r.success]
    if not successful:
        console.print("[yellow]没有成功分析的数据可导出[/yellow]")
        return

    count = 0
    for result in successful:
        if result.report:
            if export_format == "json":
                content = result.report.to_json()
                ext = "json"
            elif export_format == "html":
                content = report_generator.render(result.report, format="html")
                ext = "html"
            elif export_format == "text":
                content = report_generator.render(result.report, format="text")
                ext = "txt"
            else:  # csv
                content = _result_to_csv_row(result)
                ext = "csv"

            filename = f"export_{result.complaint.id}.{ext}"
            filepath = output_dir / filename
            filepath = filepath.parent / "".join(c for c in filepath.name if c not in '<>:"/\\|?*')
            filepath.write_text(content, encoding="utf-8")
            count += 1

    console.print(f"[green]✓[/green] 已导出 {count} 份报告到 {output_dir}")


def _print_report_enhanced(result: AnalysisResult, console: Console, report_generator: ReportGenerator):
    """增强版报告输出，带语法高亮"""
    if not result.report:
        return

    # 输出摘要
    summary = result.report.get_summary()
    console.print(f"\n[bold]摘要:[/bold] {summary}\n")

    # 输出因果链
    if hasattr(result.report, "causality_chains") and result.report.causality_chains:
        console.print("[bold]因果链:[/bold]")
        for i, chain in enumerate(result.report.causality_chains, 1):
            console.print(f"  [cyan]{i}.[/cyan] {chain}")

    # 输出根因分类
    if result.report.category_distribution:
        console.print("\n[bold]根因分类:[/bold]")
        for cat, data in result.report.category_distribution.items():
            console.print(f"  [yellow]•[/yellow] {cat}: {data['count']}条 ({data['percentage']}%)")

    # 输出优先级
    if hasattr(result.report, "priority") and result.report.priority:
        priority_color = {
            "high": "red",
            "medium": "yellow",
            "low": "green"
        }.get(result.report.priority, "white")
        console.print(f"\n[bold]优先级:[/bold] [{priority_color}]{result.report.priority}[/{priority_color}]")

    # 输出处理建议
    if hasattr(result.report, "recommendations") and result.report.recommendations:
        console.print("\n[bold]处理建议:[/bold]")
        for i, rec in enumerate(result.report.recommendations, 1):
            console.print(f"  [green]{i}.[/green] {rec}")

    console.print()


def _show_history(history: list[AnalysisResult]):
    """显示分析历史"""
    if not history:
        console.print("[yellow]暂无分析历史[/yellow]")
        return

    console.print(f"\n[bold]分析历史 (共 {len(history)} 条)[/bold]")
    for i, result in enumerate(history, 1):
        status = "[green]成功[/green]" if result.success else "[red]失败[/red]"
        console.print(f"  {i}. [{status}] {result.complaint.content[:40]}...")


def _show_stats(history: list[AnalysisResult]):
    """显示统计信息"""
    if not history:
        console.print("[yellow]暂无数据[/yellow]")
        return

    successful = [r for r in history if r.success]
    failed = [r for r in history if not r.success]

    console.print("\n[bold]统计信息[/bold]")
    console.print(f"  总数: {len(history)}")
    console.print(f"  成功: [green]{len(successful)}[/green]")
    console.print(f"  失败: [red]{len(failed)}[/red]")


if __name__ == "__main__":
    cli()
