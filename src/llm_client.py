"""LLM客户端模块 - 封装LLM API调用，支持OpenAI和Anthropic双后端"""

import os
import time
from abc import ABC, abstractmethod
from functools import wraps
from typing import Any, cast

import anthropic
from dotenv import load_dotenv
from openai import OpenAI

# 加载环境变量
load_dotenv()


class LLMError(Exception):
    """LLM调用异常基类"""
    pass


class OpenAIError(LLMError):
    """OpenAI API调用异常"""
    pass


class AnthropicError(LLMError):
    """Anthropic API调用异常"""
    pass


def retry_with_backoff(max_retries: int = 3, initial_delay: float = 1.0, backoff_factor: float = 2.0):
    """带指数退避的重试装饰器

    Args:
        max_retries: 最大重试次数
        initial_delay: 初始延迟（秒）
        backoff_factor: 退避因子
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            delay = initial_delay
            last_exception = None

            for attempt in range(max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except (OpenAIError, AnthropicError) as e:
                    last_exception = e
                    if attempt < max_retries:
                        time.sleep(delay)
                        delay *= backoff_factor
                    else:
                        raise

            raise last_exception

        return wrapper
    return decorator


class LLMClient(ABC):
    """LLM客户端基类"""

    @abstractmethod
    def complete(self, prompt: str, system_prompt: str | None = None, **kwargs) -> str:
        """生成文本补全

        Args:
            prompt: 用户提示
            system_prompt: 系统提示（可选）
            **kwargs: 额外参数

        Returns:
            生成的文本
        """
        pass

    @abstractmethod
    def chat(self, messages: list[dict[str, str]], **kwargs) -> str:
        """聊天对话

        Args:
            messages: 消息列表，格式为 [{"role": "user", "content": "..."}]
            **kwargs: 额外参数

        Returns:
            生成的回复
        """
        pass

    @abstractmethod
    def supports_system_prompt(self) -> bool:
        """检查是否支持系统提示

        Returns:
            是否支持
        """
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """检查API是否可用

        Returns:
            API密钥是否配置
        """
        pass


class OpenAIClient(LLMClient):
    """OpenAI API客户端"""

    def __init__(self, api_key: str | None = None, model: str = "gpt-4o", **kwargs):
        """初始化OpenAI客户端

        Args:
            api_key: API密钥，默认从环境变量读取
            model: 模型名称，默认gpt-4o
            **kwargs: 传递给OpenAI客户端的额外参数
        """
        self.api_key = api_key or os.getenv("OPENAI_API_KEY")
        self.model = model
        self._client = None

        if self.api_key:
            self._client = OpenAI(api_key=self.api_key, **kwargs)

    @property
    def client(self) -> OpenAI | None:
        """获取OpenAI客户端实例"""
        return self._client

    def is_available(self) -> bool:
        """检查API是否可用

        Returns:
            API密钥是否配置
        """
        return self._client is not None

    @retry_with_backoff(max_retries=3)
    def complete(self, prompt: str, system_prompt: str | None = None, **kwargs) -> str:
        """生成文本补全

        Args:
            prompt: 用户提示
            system_prompt: 系统提示（可选）
            **kwargs: 额外参数（如 temperature, max_tokens 等）

        Returns:
            生成的文本
        """
        if not self.is_available():
            raise OpenAIError("OpenAI API密钥未配置或无效")

        assert self._client is not None
        messages: list[dict[str, str]] = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        try:
            response = self._client.chat.completions.create(
                model=self.model,
                messages=cast(Any, messages),
                **kwargs
            )
            content = response.choices[0].message.content
            return content if content is not None else ""
        except Exception as e:
            raise OpenAIError(f"OpenAI API调用失败: {str(e)}") from e

    def chat(self, messages: list[dict[str, str]], **kwargs) -> str:
        """聊天对话

        Args:
            messages: 消息列表
            **kwargs: 额外参数

        Returns:
            生成的回复
        """
        return self.complete("", system_prompt=None, **kwargs) if not messages else self._chat_impl(messages, **kwargs)

    def _chat_impl(self, messages: list[dict[str, str]], **kwargs) -> str:
        """聊天实现

        Args:
            messages: 消息列表
            **kwargs: 额外参数

        Returns:
            生成的回复
        """
        if not self.is_available():
            raise OpenAIError("OpenAI API密钥未配置或无效")

        assert self._client is not None
        try:
            response = self._client.chat.completions.create(
                model=self.model,
                messages=cast(Any, messages),
                **kwargs
            )
            content = response.choices[0].message.content
            return content if content is not None else ""
        except Exception as e:
            raise OpenAIError(f"OpenAI API调用失败: {str(e)}") from e

    def supports_system_prompt(self) -> bool:
        """检查是否支持系统提示

        Returns:
            始终返回True
        """
        return True


class AnthropicClient(LLMClient):
    """Anthropic API客户端"""

    def __init__(self, api_key: str | None = None, model: str = "claude-sonnet-4-20250514", **kwargs):
        """初始化Anthropic客户端

        Args:
            api_key: API密钥，默认从环境变量读取
            model: 模型名称，默认claude-sonnet-4-20250514
            **kwargs: 传递给Anthropic客户端的额外参数
        """
        self.api_key = api_key or os.getenv("ANTHROPIC_API_KEY")
        self.model = model
        self._client = None

        if self.api_key:
            try:
                # 过滤可能导致httpx兼容问题的参数（如proxy环境变量）
                safe_kwargs = {k: v for k, v in kwargs.items() if k not in ("proxies", "base_url")}
                self._client = anthropic.Anthropic(api_key=self.api_key, **safe_kwargs)
            except Exception:
                # SDK初始化失败（如代理配置问题），标记为不可用
                self._client = None

    @property
    def client(self) -> anthropic.Anthropic | None:
        """获取Anthropic客户端实例"""
        return self._client

    def is_available(self) -> bool:
        """检查API是否可用

        Returns:
            API密钥是否配置
        """
        return self._client is not None

    @retry_with_backoff(max_retries=3)
    def complete(self, prompt: str, system_prompt: str | None = None, **kwargs) -> str:
        """生成文本补全

        Args:
            prompt: 用户提示
            system_prompt: 系统提示（可选）
            **kwargs: 额外参数（如 temperature, max_tokens 等）

        Returns:
            生成的文本
        """
        if not self.is_available():
            raise AnthropicError("Anthropic API密钥未配置或无效")

        assert self._client is not None
        try:
            response = self._client.messages.create(
                model=self.model,
                max_tokens=kwargs.get("max_tokens", 1024),
                system=system_prompt or "",
                messages=[{"role": "user", "content": prompt}],
                temperature=kwargs.get("temperature", 0.7),
            )
            text = response.content[0].text
            return text if text is not None else ""
        except Exception as e:
            raise AnthropicError(f"Anthropic API调用失败: {str(e)}") from e

    def chat(self, messages: list[dict[str, str]], **kwargs) -> str:
        """聊天对话

        Args:
            messages: 消息列表
            **kwargs: 额外参数

        Returns:
            生成的回复
        """
        if not self.is_available():
            raise AnthropicError("Anthropic API密钥未配置或无效")

        assert self._client is not None
        # 转换消息格式：OpenAI格式 -> Anthropic格式
        anthropic_messages: list[dict[str, str]] = []
        system_prompt = ""

        for msg in messages:
            role = msg.get("role", "user")
            content = msg.get("content", "")

            if role == "system":
                system_prompt = content
            elif role == "user":
                anthropic_messages.append({"role": "user", "content": content})
            elif role == "assistant":
                anthropic_messages.append({"role": "assistant", "content": content})

        try:
            response = self._client.messages.create(
                model=self.model,
                max_tokens=kwargs.get("max_tokens", 1024),
                system=system_prompt,
                messages=cast(Any, anthropic_messages),
                temperature=kwargs.get("temperature", 0.7),
            )
            text = response.content[0].text
            return text if text is not None else ""
        except Exception as e:
            raise AnthropicError(f"Anthropic API调用失败: {str(e)}") from e

    def supports_system_prompt(self) -> bool:
        """检查是否支持系统提示

        Returns:
            始终返回True
        """
        return True


class ModelFactory:
    """LLM模型工厂类：根据配置返回对应客户端"""

    _CLIENTS: dict[str, type[LLMClient]] = {
        "openai": OpenAIClient,
        "anthropic": AnthropicClient,
        "gpt-4o": OpenAIClient,
        "gpt-4o-mini": OpenAIClient,
        "claude-sonnet-4-20250514": AnthropicClient,
        "claude-opus-4-20250514": AnthropicClient,
    }

    @classmethod
    def get_client(cls, model: str | None = None, **kwargs) -> LLMClient:
        """根据模型名称获取对应的客户端

        Args:
            model: 模型名称（如 "gpt-4o", "claude-sonnet-4-20250514"）
                 如果为None，则自动检测可用客户端
            **kwargs: 传递给客户端的额外参数

        Returns:
            LLM客户端实例

        Raises:
            ValueError: 无法找到合适的客户端
        """
        # 如果未指定模型，尝试自动检测
        if model is None:
            # 优先使用OpenAI（如果可用）
            openai_key = os.getenv("OPENAI_API_KEY")
            anthropic_key = os.getenv("ANTHROPIC_API_KEY")

            if openai_key:
                return OpenAIClient(api_key=openai_key, **kwargs)
            elif anthropic_key:
                return AnthropicClient(api_key=anthropic_key, **kwargs)
            else:
                raise ValueError("未配置任何LLM API密钥")

        # 根据模型名称确定客户端类型
        model_lower = model.lower()

        # 显式指定的模型
        if model_lower in cls._CLIENTS:
            client_class = cls._CLIENTS[model_lower]
            return client_class(**kwargs)

        # 通过前缀判断
        if "gpt" in model_lower or "openai" in model_lower:
            return OpenAIClient(model=model, **kwargs)
        elif "claude" in model_lower:
            return AnthropicClient(model=model, **kwargs)
        else:
            # 默认为OpenAI
            return OpenAIClient(model=model, **kwargs)

    @classmethod
    def list_supported_models(cls) -> list[str]:
        """获取支持的模型列表

        Returns:
            支持的模型名称列表
        """
        return list(set(cls._CLIENTS.keys()))

    @classmethod
    def register_client(cls, model_name: str, client_class: type[LLMClient]) -> None:
        """注册新的客户端类型

        Args:
            model_name: 模型名称
            client_class: 客户端类
        """
        cls._CLIENTS[model_name.lower()] = client_class
