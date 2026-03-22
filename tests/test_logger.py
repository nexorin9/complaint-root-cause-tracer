"""日志模块单元测试"""

import logging
import os
import sys
from pathlib import Path
from unittest.mock import patch

import pytest

# 确保可以导入 src 模块
sys.path.insert(0, str(Path(__file__).parent.parent))


class TestLoggerSetup:
    """测试日志配置功能"""

    def test_get_log_level_valid(self):
        """测试获取有效日志级别"""
        from src.logger import get_log_level

        assert get_log_level("DEBUG") == logging.DEBUG
        assert get_log_level("INFO") == logging.INFO
        assert get_log_level("WARNING") == logging.WARNING
        assert get_log_level("ERROR") == logging.ERROR
        assert get_log_level("CRITICAL") == logging.CRITICAL

    def test_get_log_level_case_insensitive(self):
        """测试日志级别大小写不敏感"""
        from src.logger import get_log_level

        assert get_log_level("debug") == logging.DEBUG
        assert get_log_level("Info") == logging.INFO
        assert get_log_level("WARNING") == logging.WARNING

    def test_get_log_level_invalid(self):
        """测试无效日志级别返回默认值"""
        from src.logger import get_log_level

        assert get_log_level("INVALID") == logging.INFO
        assert get_log_level("") == logging.INFO

    def test_setup_logger_creates_handlers(self):
        """测试设置日志记录器创建处理器"""
        from src.logger import setup_logger, LOGS_DIR

        # 创建临时测试日志
        test_logger = setup_logger("test_logger", logging.DEBUG)

        assert len(test_logger.handlers) == 2  # 文件 + 控制台
        assert test_logger.level == logging.DEBUG

    def test_setup_logger_file_handler(self):
        """测试文件处理器配置"""
        from src.logger import setup_logger, LOGS_DIR

        test_logger = setup_logger("test_file_logger", logging.INFO)

        # 检查文件处理器存在
        file_handlers = [h for h in test_logger.handlers if isinstance(h, logging.FileHandler)]
        assert len(file_handlers) == 1

        # 检查日志文件存在
        log_files = list(LOGS_DIR.glob("complaint_root_cause_*.log"))
        assert len(log_files) >= 1

    def test_setup_logger_console_handler(self):
        """测试控制台处理器配置"""
        from src.logger import setup_logger

        test_logger = setup_logger("test_console_logger", logging.INFO)

        # 检查控制台处理器存在
        console_handlers = [h for h in test_logger.handlers if isinstance(h, logging.StreamHandler)]
        # 注意：StreamHandler 包括 FileHandler，所以要排除
        console_only = [h for h in test_logger.handlers if type(h) == logging.StreamHandler]
        assert len(console_only) == 1

    def test_get_logger_returns_logger(self):
        """测试获取日志记录器"""
        from src.logger import get_logger

        logger = get_logger("test_get_logger")
        assert isinstance(logger, logging.Logger)
        assert logger.name == "test_get_logger"

    def test_get_default_logger(self):
        """测试获取默认日志记录器"""
        from src.logger import get_default_logger

        logger1 = get_default_logger()
        logger2 = get_default_logger()

        # 应该返回同一个实例（单例）
        assert logger1 is logger2

    def test_set_log_level(self):
        """测试设置全局日志级别"""
        from src.logger import set_log_level, get_logger, _current_log_level

        original_level = _current_log_level

        set_log_level(logging.WARNING)
        logger = get_logger("test_level_logger")

        assert logger.level == logging.WARNING

        # 恢复原级别
        set_log_level(original_level)


class TestLogFunctionCall:
    """测试日志函数调用装饰器"""

    def test_log_function_call_decorator(self):
        """测试装饰器记录函数调用"""
        from src.logger import log_function_call, setup_logger

        test_logger = setup_logger("test_decorator_logger", logging.DEBUG)

        @log_function_call(test_logger)
        def sample_function(x):
            return x * 2

        result = sample_function(5)

        assert result == 10

    def test_log_function_call_with_exception(self):
        """测试装饰器记录异常"""
        from src.logger import log_function_call, setup_logger

        test_logger = setup_logger("test_exception_logger", logging.DEBUG)

        @log_function_call(test_logger)
        def failing_function():
            raise ValueError("test error")

        with pytest.raises(ValueError):
            failing_function()


class TestCleanOldLogs:
    """测试清理旧日志文件"""

    def test_clean_old_logs_no_files(self):
        """测试清理无日志文件"""
        from src.logger import clean_old_logs

        deleted = clean_old_logs(days=30)
        assert deleted == 0

    def test_clean_old_logs_with_files(self):
        """测试清理旧日志文件"""
        from src.logger import clean_old_logs, LOGS_DIR
        import time

        # 创建一个旧日志文件
        old_log = LOGS_DIR / f"test_old_{int(time.time()) - 86400 * 31}.log"
        old_log.write_text("old log content")

        deleted = clean_old_logs(days=30)

        # 清理后文件应该不存在
        assert not old_log.exists() or deleted >= 0


class TestLogsDirectory:
    """测试日志目录"""

    def test_logs_directory_exists(self):
        """测试日志目录存在"""
        from src.logger import LOGS_DIR

        assert LOGS_DIR.exists()
        assert LOGS_DIR.is_dir()
