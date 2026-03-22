"""配置管理模块 - 支持YAML配置文件的加载和优先级管理"""

import os
from contextlib import suppress
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional

import yaml
from dotenv import load_dotenv

# 加载环境变量
load_dotenv()


class ConfigurationError(Exception):
    """配置异常"""
    pass


@dataclass
class LLMConfig:
    """LLM配置"""
    model: str = "gpt-4o"
    api_key_source: str = "env"
    api_key: str | None = None
    temperature: float = 0.7
    max_tokens: int = 1024


@dataclass
class AnalysisConfig:
    """分析配置"""
    max_depth: int = 3
    cache_enabled: bool = True
    parallel: int = 1


@dataclass
class ReportConfig:
    """报告配置"""
    default_format: str = "json"
    output_dir: str = "output"


@dataclass
class LoggingConfig:
    """日志配置"""
    level: str = "INFO"
    file: str = "logs/app.log"
    console: bool = True


@dataclass
class WebConfig:
    """Web应用配置"""
    port: int = 5000
    debug: bool = False
    host: str = "127.0.0.1"


@dataclass
class AppConfig:
    """应用配置"""
    llm: LLMConfig = field(default_factory=LLMConfig)
    analysis: AnalysisConfig = field(default_factory=AnalysisConfig)
    report: ReportConfig = field(default_factory=ReportConfig)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    web: WebConfig = field(default_factory=WebConfig)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AppConfig":
        """从字典创建配置对象"""
        llm_data = data.get("llm", {})
        analysis_data = data.get("analysis", {})
        report_data = data.get("report", {})
        logging_data = data.get("logging", {})
        web_data = data.get("web", {})

        return cls(
            llm=LLMConfig(**llm_data) if llm_data else LLMConfig(),
            analysis=AnalysisConfig(**analysis_data) if analysis_data else AnalysisConfig(),
            report=ReportConfig(**report_data) if report_data else ReportConfig(),
            logging=LoggingConfig(**logging_data) if logging_data else LoggingConfig(),
            web=WebConfig(**web_data) if web_data else WebConfig(),
        )

    def to_dict(self) -> dict[str, Any]:
        """转换为字典"""
        return {
            "llm": {
                "model": self.llm.model,
                "api_key_source": self.llm.api_key_source,
                "temperature": self.llm.temperature,
                "max_tokens": self.llm.max_tokens,
            },
            "analysis": {
                "max_depth": self.analysis.max_depth,
                "cache_enabled": self.analysis.cache_enabled,
                "parallel": self.analysis.parallel,
            },
            "report": {
                "default_format": self.report.default_format,
                "output_dir": self.report.output_dir,
            },
            "logging": {
                "level": self.logging.level,
                "file": self.logging.file,
                "console": self.logging.console,
            },
            "web": {
                "port": self.web.port,
                "debug": self.web.debug,
                "host": self.web.host,
            },
        }


class ConfigLoader:
    """配置加载器

    支持优先级：命令行参数 > 环境变量 > 配置文件 > 默认值
    """

    _instance: Optional["ConfigLoader"] = None
    _config: AppConfig | None = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    @classmethod
    def get_config(
        cls,
        config_file: str | None = None,
        # CLI 覆盖参数
        model: str | None = None,
        max_depth: int | None = None,
        cache_enabled: bool | None = None,
        parallel: int | None = None,
        format: str | None = None,
        verbose: bool | None = None,
        port: int | None = None,
        debug: bool | None = None,
    ) -> AppConfig:
        """获取配置（带优先级）

        Args:
            config_file: 配置文件路径
            model: LLM模型（CLI覆盖）
            max_depth: 最大追溯深度（CLI覆盖）
            cache_enabled: 是否启用缓存（CLI覆盖）
            parallel: 并发数（CLI覆盖）
            format: 默认报告格式（CLI覆盖）
            verbose: 详细日志（CLI覆盖）
            port: Web端口（CLI覆盖）
            debug: Web调试模式（CLI覆盖）

        Returns:
            应用配置对象
        """
        if cls._config is None:
            cls._config = cls._load_config(config_file)

        # 应用CLI覆盖
        if any([
            model is not None,
            max_depth is not None,
            cache_enabled is not None,
            parallel is not None,
            format is not None,
            verbose is not None,
            port is not None,
            debug is not None,
        ]):
            return cls._apply_overrides(
                cls._config,
                model=model,
                max_depth=max_depth,
                cache_enabled=cache_enabled,
                parallel=parallel,
                format=format,
                verbose=verbose,
                port=port,
                debug=debug,
            )

        return cls._config

    @classmethod
    def _load_config(cls, config_file: str | None = None) -> AppConfig:
        """加载配置文件"""
        # 查找配置文件
        if config_file is None:
            config_file = os.getenv("CONFIG_FILE", "config.yaml")

        config_path = Path(config_file)

        # 如果配置文件不存在，返回默认配置
        if not config_path.exists():
            return AppConfig()

        try:
            with open(config_path, encoding="utf-8") as f:
                data = yaml.safe_load(f)

            if data is None:
                return AppConfig()

            config = AppConfig.from_dict(data)

            # 从环境变量覆盖配置
            config = cls._apply_env_overrides(config)

            return config

        except yaml.YAMLError as e:
            raise ConfigurationError(f"配置文件解析失败: {e}") from e
        except Exception as e:
            raise ConfigurationError(f"配置加载失败: {e}") from e

    @classmethod
    def _apply_env_overrides(cls, config: AppConfig) -> AppConfig:
        """从环境变量覆盖配置"""
        # LLM配置
        env_model = os.getenv("LLM_MODEL")
        if env_model:
            config.llm.model = env_model

        env_temp = os.getenv("LLM_TEMPERATURE")
        if env_temp:
            with suppress(ValueError):
                config.llm.temperature = float(env_temp)

        # 分析配置
        env_depth = os.getenv("MAX_DEPTH")
        if env_depth:
            with suppress(ValueError):
                config.analysis.max_depth = int(env_depth)

        env_cache = os.getenv("CACHE_ENABLED")
        if env_cache:
            config.analysis.cache_enabled = env_cache.lower() in ("true", "1", "yes")

        env_parallel = os.getenv("PARALLEL")
        if env_parallel:
            with suppress(ValueError):
                config.analysis.parallel = int(env_parallel)

        # 报告配置
        env_format = os.getenv("DEFAULT_FORMAT")
        if env_format:
            config.report.default_format = env_format

        # 日志配置
        env_log_level = os.getenv("LOG_LEVEL")
        if env_log_level:
            config.logging.level = env_log_level

        # Web配置
        env_port = os.getenv("WEB_PORT")
        if env_port:
            with suppress(ValueError):
                config.web.port = int(env_port)

        env_debug = os.getenv("WEB_DEBUG")
        if env_debug:
            config.web.debug = env_debug.lower() in ("true", "1", "yes")

        return config

    @classmethod
    def _apply_overrides(
        cls,
        config: AppConfig,
        model: str | None = None,
        max_depth: int | None = None,
        cache_enabled: bool | None = None,
        parallel: int | None = None,
        format: str | None = None,
        verbose: bool | None = None,
        port: int | None = None,
        debug: bool | None = None,
    ) -> AppConfig:
        """应用CLI覆盖参数"""
        # 创建副本
        new_config = AppConfig.from_dict(config.to_dict())

        # LLM配置
        if model is not None:
            new_config.llm.model = model

        # 分析配置
        if max_depth is not None:
            new_config.analysis.max_depth = max_depth

        if cache_enabled is not None:
            new_config.analysis.cache_enabled = cache_enabled

        if parallel is not None:
            new_config.analysis.parallel = parallel

        # 报告配置
        if format is not None:
            new_config.report.default_format = format

        # 日志配置
        if verbose is not None and verbose:
            new_config.logging.level = "DEBUG"

        # Web配置
        if port is not None:
            new_config.web.port = port

        if debug is not None:
            new_config.web.debug = debug

        return new_config

    @classmethod
    def reset(cls) -> None:
        """重置配置（用于测试）"""
        cls._config = None


def get_config(
    config_file: str | None = None,
    **overrides
) -> AppConfig:
    """获取配置的便捷函数"""
    return ConfigLoader.get_config(config_file=config_file, **overrides)
