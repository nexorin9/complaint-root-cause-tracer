"""CLI模块单元测试"""

import os
import sys
from pathlib import Path
from unittest.mock import patch, MagicMock

import pytest

# 确保项目路径正确
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))


class TestCLI:
    """CLI功能测试"""

    def test_cli_import(self):
        """测试CLI模块可以正常导入"""
        from src.cli import cli, CLIOutput
        assert cli is not None
        assert CLIOutput is not None

    def test_cli_output_methods(self):
        """测试CLIOutput类的输出方法"""
        from src.cli import CLIOutput

        # 测试方法存在
        assert hasattr(CLIOutput, 'print_banner')
        assert hasattr(CLIOutput, 'print_success')
        assert hasattr(CLIOutput, 'print_error')
        assert hasattr(CLIOutput, 'print_warning')
        assert hasattr(CLIOutput, 'print_info')
        assert hasattr(CLIOutput, 'print_result')
        assert hasattr(CLIOutput, 'print_statistics')

    def test_result_to_csv_row(self):
        """测试CSV行转换函数"""
        from src.cli import _result_to_csv_row
        from src.engine import AnalysisResult
        from src.models import Complaint

        # 创建测试投诉
        complaint = Complaint(
            id="TEST001",
            timestamp="2024-01-01",
            complainant="测试人",
            content="测试投诉内容",
            department="测试科室",
            handling_result=""
        )

        # 创建失败结果
        result = AnalysisResult(
            complaint=complaint,
            success=False,
            error="测试错误"
        )

        csv_row = _result_to_csv_row(result)
        assert "TEST001" in csv_row
        assert "测试科室" in csv_row
        assert "False" in csv_row

    def test_show_history_empty(self):
        """测试空历史记录显示"""
        from src.cli import _show_history

        # 不应抛出异常
        _show_history([])

    def test_show_stats_empty(self):
        """测试空统计数据显示"""
        from src.cli import _show_stats

        # 不应抛出异常
        _show_stats([])

    @patch('src.cli.ComplaintAnalysisEngine')
    def test_analyze_command_file_not_found(self, mock_engine):
        """测试analyze命令处理不存在的文件"""
        from click.testing import CliRunner
        from src.cli import analyze

        runner = CliRunner()
        with runner.isolated_filesystem():
            # 传入不存在的文件
            result = runner.invoke(analyze, ['--input', 'nonexistent.csv'])

            # 应该退出并报错
            assert result.exit_code != 0

    @patch('src.cli.ComplaintAnalysisEngine')
    def test_batch_command_no_files(self, mock_engine):
        """测试batch命令处理空目录"""
        from click.testing import CliRunner
        from src.cli import batch

        runner = CliRunner()
        with runner.isolated_filesystem():
            # 创建空目录
            os.makedirs('empty_dir')
            result = runner.invoke(batch, ['--input-dir', 'empty_dir'])

            # 应该退出
            assert result.exit_code == 0


class TestCLIIntegration:
    """CLI集成测试（使用测试数据）"""

    def test_help_option(self):
        """测试--help选项"""
        from click.testing import CliRunner
        from src.cli import cli

        runner = CliRunner()
        result = runner.invoke(cli, ['--help'])
        assert result.exit_code == 0
        assert '投诉根因反向追溯系统' in result.output

    def test_version_option(self):
        """测试--version选项"""
        from click.testing import CliRunner
        from src.cli import cli

        runner = CliRunner()
        result = runner.invoke(cli, ['--version'])
        assert result.exit_code == 0

    def test_analyze_help(self):
        """测试analyze子命令帮助"""
        from click.testing import CliRunner
        from src.cli import analyze

        runner = CliRunner()
        result = runner.invoke(analyze, ['--help'])
        assert result.exit_code == 0
        assert '输入投诉数据文件路径' in result.output

    def test_batch_help(self):
        """测试batch子命令帮助"""
        from click.testing import CliRunner
        from src.cli import batch

        runner = CliRunner()
        result = runner.invoke(batch, ['--help'])
        assert result.exit_code == 0
        assert '批量分析' in result.output

    def test_interactive_help(self):
        """测试interactive子命令帮助"""
        from click.testing import CliRunner
        from src.cli import interactive

        runner = CliRunner()
        result = runner.invoke(interactive, ['--help'])
        assert result.exit_code == 0
        assert '交互式' in result.output
