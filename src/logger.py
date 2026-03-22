"""日志模块 - 配置日志记录和错误处理机制"""

import logging
import sys
from datetime import datetime
from pathlib import Path

# 项目根目录
PROJECT_ROOT = Path(__file__).parent.parent
LOGS_DIR = PROJECT_ROOT / "logs"

# 确保 logs 目录存在
LOGS_DIR.mkdir(exist_ok=True)

# 默认日志格式
DEFAULT_FORMAT = "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
DEFAULT_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

# 日志级别名称映射
LOG_LEVEL_NAMES = {
    "DEBUG": logging.DEBUG,
    "INFO": logging.INFO,
    "WARNING": logging.WARNING,
    "ERROR": logging.ERROR,
    "CRITICAL": logging.CRITICAL,
}

# 全局日志级别
_current_log_level = logging.INFO


def get_log_level(name: str = "INFO") -> int:
    """获取日志级别

    Args:
        name: 日志级别名称

    Returns:
        日志级别对应整数值
    """
    return LOG_LEVEL_NAMES.get(name.upper(), logging.INFO)


def setup_logger(
    name: str = "complaint_root_cause",
    level: int = logging.INFO,
    log_file: str | None = None,
    console: bool = True,
) -> logging.Logger:
    """配置并返回日志记录器

    Args:
        name: 日志记录器名称
        level: 日志级别
        log_file: 日志文件路径（如果为 None，则使用默认路径）
        console: 是否输出到控制台

    Returns:
        配置好的日志记录器
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.propagate = False

    # 清除已有的处理器
    logger.handlers.clear()

    formatter = logging.Formatter(DEFAULT_FORMAT, DEFAULT_DATE_FORMAT)

    # 文件处理器
    if log_file:
        file_path = log_file
    else:
        # 默认日志文件：complaint_root_cause_YYYYMMDD.log
        date_str = datetime.now().strftime("%Y%m%d")
        file_path = str(LOGS_DIR / f"complaint_root_cause_{date_str}.log")

    file_handler = logging.FileHandler(file_path, encoding="utf-8")
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    # 控制台处理器
    if console:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    return logger


def set_log_level(level: int) -> None:
    """设置全局日志级别

    Args:
        level: 日志级别
    """
    global _current_log_level
    _current_log_level = level

    # 更新所有已存在的日志记录器
    root_logger = logging.getLogger("complaint_root_cause")
    root_logger.setLevel(level)
    for handler in root_logger.handlers:
        handler.setLevel(level)


def get_logger(name: str = "complaint_root_cause") -> logging.Logger:
    """获取日志记录器

    如果日志记录器不存在，则创建一个默认配置的记录器。

    Args:
        name: 日志记录器名称

    Returns:
        日志记录器
    """
    logger = logging.getLogger(name)

    # 如果日志记录器没有处理器，则创建一个默认配置
    if not logger.handlers:
        return setup_logger(name, _current_log_level)

    return logger


def log_function_call(logger: logging.Logger):
    """装饰器：记录函数调用

    Args:
        logger: 日志记录器

    Returns:
        装饰器函数
    """
    def decorator(func):
        def wrapper(*args, **kwargs):
            logger.debug(f"调用函数: {func.__name__} (args={args}, kwargs={kwargs})")
            try:
                result = func(*args, **kwargs)
                logger.debug(f"函数 {func.__name__} 执行成功")
                return result
            except Exception as e:
                logger.error(f"函数 {func.__name__} 执行失败: {e}")
                raise
        return wrapper
    return decorator


def clean_old_logs(days: int = 30) -> int:
    """清理旧日志文件

    Args:
        days: 保留天数

    Returns:
        删除的文件数量
    """
    if not LOGS_DIR.exists():
        return 0

    import time
    cutoff_time = time.time() - (days * 24 * 60 * 60)
    deleted_count = 0

    for log_file in LOGS_DIR.glob("*.log"):
        if log_file.stat().st_mtime < cutoff_time:
            log_file.unlink()
            deleted_count += 1

    return deleted_count


# 预配置的根日志记录器
_default_logger: logging.Logger | None = None


def get_default_logger() -> logging.Logger:
    """获取默认日志记录器（全局单例）

    Returns:
        默认日志记录器
    """
    global _default_logger
    if _default_logger is None:
        _default_logger = setup_logger("complaint_root_cause", _current_log_level)
    return _default_logger
