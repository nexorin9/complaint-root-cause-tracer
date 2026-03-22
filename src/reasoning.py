"""因果链推理模块 - 实现Chain-of-Thought因果链推理引擎"""

import json
import re
from dataclasses import dataclass, field
from typing import Any

from src.cache import LLMCache, get_cache
from src.llm_client import LLMClient, ModelFactory


@dataclass
class CausalityChain:
    """表示一条因果链（cause → effect → upstream_cause）

    属性:
        level: 因果链层级（0为原始投诉，逐级向上追溯）
        effect: 当前层级的直接结果/表现
        cause: 导致该结果的直接原因
        upstream_chains: 上游因果链列表（递归引用）
        reasoning: 推理过程说明
    """
    level: int
    effect: str
    cause: str
    upstream_chains: list["CausalityChain"] = field(default_factory=list)
    reasoning: str = ""

    def to_dict(self) -> dict:
        """转换为字典

        Returns:
            因果链的字典表示
        """
        return {
            "level": self.level,
            "effect": self.effect,
            "cause": self.cause,
            "reasoning": self.reasoning,
            "upstream_chains": [c.to_dict() for c in self.upstream_chains] if self.upstream_chains else []
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CausalityChain":
        """从字典创建 CausalityChain 实例

        Args:
            data: 包含因果链数据的字典

        Returns:
            CausalityChain 实例
        """
        upstream = [cls.from_dict(c) for c in data.get("upstream_chains", [])]
        return cls(
            level=data.get("level", 0),
            effect=data.get("effect", ""),
            cause=data.get("cause", ""),
            reasoning=data.get("reasoning", ""),
            upstream_chains=upstream
        )


class ChainOfThoughtEngine:
    """Chain-of-Thought 推理引擎

    使用 Chain-of-Thought prompting 引导 LLM 输出因果推理过程，
    从投诉文本向上游追溯问题根因。
    """

    DEFAULT_SYSTEM_PROMPT = """你是一位医院投诉根因分析专家，擅长使用5Why分析法追溯问题根因。

## 你的任务
从患者投诉内容出发，向上追溯问题根因，生成因果链报告。

## 5Why分析法说明
5Why（五个为什么）是一种根本原因分析方法，通过连续追问"为什么"来揭示问题的深层原因。
- 第1个为什么：患者直接遇到的问题是什么？
- 第2个为什么：导致这个问题的直接原因是什么？
- 第3个为什么：这个原因背后的系统/流程问题是什么？
- 第4个为什么：为什么系统/流程会存在这个问题？
- 第5个为什么：根本原因是什么？

## 因果链格式要求
请按以下JSON格式输出因果链（每条链最多追溯3层）：

```json
[
  {
    "level": 0,
    "effect": "患者直接遇到的问题/投诉内容",
    "cause": "导致该问题的直接原因",
    "reasoning": "推理说明：为什么认为这个是直接原因",
    "upstream_chains": [
      {
        "level": 1,
        "effect": "上一层的原因导致的中间结果",
        "cause": "导致该中间结果的直接原因",
        "reasoning": "推理说明",
        "upstream_chains": [
          {
            "level": 2,
            "effect": "第二层原因导致的更上游结果",
            "cause": "根本原因",
            "reasoning": "推理说明"
          }
        ]
      }
    ]
  }
]
```

## 注意事项
1. 每条因果链从患者投诉出发，逐级向上追溯
2. 原因分析应该覆盖：流程问题、系统问题、人员问题、管理问题四个维度
3. 最终的根本原因应该具体、可改进
4. 只输出JSON，不要输出其他内容
"""

    def __init__(
        self,
        llm_client: LLMClient | None = None,
        max_depth: int = 3,
        model: str | None = None,
        cache: LLMCache | None = None,
        cache_enabled: bool = True
    ):
        """初始化因果推理引擎

        Args:
            llm_client: LLM客户端实例，如果为None则自动创建
            max_depth: 最大追溯层数，默认3层
            model: 使用的模型名称
            cache: 缓存实例，如果为None则使用全局缓存
            cache_enabled: 是否启用缓存
        """
        self.llm_client: LLMClient | None = None
        if llm_client is None:
            try:
                self.llm_client = ModelFactory.get_client(model)
            except ValueError:
                # 无API密钥时创建不可用的客户端
                self.llm_client = None
        else:
            self.llm_client = llm_client

        self.max_depth = max_depth
        self.model = model
        self._cache = cache if cache is not None else get_cache(enabled=cache_enabled)
        self._cache_enabled = cache_enabled

    def _build_prompt(self, complaint_text: str, department: str = "") -> str:
        """构造带推理引导的prompt

        Args:
            complaint_text: 投诉文本内容
            department: 被投诉科室（可选）

        Returns:
            构造好的prompt
        """
        prompt = f"## 投诉内容\n{complaint_text}\n\n"
        if department:
            prompt += f"## 被投诉科室\n{department}\n\n"
        prompt += """## 请分析
请使用5Why分析法，从这条投诉出发，向上追溯问题根因。
关注以下四个维度：流程问题、系统问题、人员问题、管理问题。
请输出JSON格式的因果链报告。"""
        return prompt

    def _parse_response(self, response: str) -> list[CausalityChain]:
        """解析LLM输出的因果链

        Args:
            response: LLM返回的原始文本

        Returns:
            CausalityChain 对象列表
        """
        chains: list[CausalityChain] = []

        # 尝试提取JSON代码块
        json_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", response)
        json_str = json_match.group(1) if json_match else response.strip()

        # 尝试解析JSON
        try:
            data = json.loads(json_str)
            if isinstance(data, list):
                for item in data:
                    chain = CausalityChain.from_dict(item)
                    chains.append(chain)
            elif isinstance(data, dict):
                chain = CausalityChain.from_dict(data)
                chains.append(chain)
        except json.JSONDecodeError:
            # JSON解析失败，尝试备用解析
            chains = self._fallback_parse(response)

        return chains

    def _fallback_parse(self, response: str) -> list[CausalityChain]:
        """备用解析方法

        当JSON解析失败时，尝试从文本中提取因果链信息

        Args:
            response: LLM返回的原始文本

        Returns:
            解析后的 CausalityChain 列表
        """
        chains: list[CausalityChain] = []

        # 尝试匹配 "effect" / "cause" 模式
        effect_matches = re.findall(
            r'(?:第\d+层|level\s*\d+)[：:]\s*(?:问题|表现|结果)?\s*[:：]?\s*(.+?)(?=\n|$)',
            response,
            re.IGNORECASE
        )

        cause_matches = re.findall(
            r'(?:原因|根因|导致)[：:]\s*(.+?)(?=\n|$)',
            response,
            re.IGNORECASE
        )

        if effect_matches and cause_matches:
            # 简单构建因果链
            chain = CausalityChain(
                level=0,
                effect=effect_matches[0].strip() if effect_matches else "",
                cause=cause_matches[0].strip() if cause_matches else "",
                reasoning="（从文本解析）"
            )
            chains.append(chain)

        return chains

    def trace(
        self,
        complaint_text: str,
        department: str = "",
        **kwargs
    ) -> list[CausalityChain]:
        """从投诉文本追溯因果链

        Args:
            complaint_text: 投诉文本内容
            department: 被投诉科室（可选）
            **kwargs: 传递给LLM的额外参数

        Returns:
            CausalityChain 对象列表

        Raises:
            LLMError: LLM调用失败
        """
        if self.llm_client is None or not self.llm_client.is_available():
            # 无可用LLM客户端，返回空链或模拟结果
            return self._mock_trace(complaint_text, department)

        # 尝试从缓存获取
        if self._cache_enabled:
            cached_chains = self._cache.get(
                complaint_text=complaint_text,
                department=department,
                max_depth=self.max_depth
            )
            if cached_chains is not None:
                # 将字典转换回 CausalityChain 对象
                return [CausalityChain.from_dict(c) for c in cached_chains]

        prompt = self._build_prompt(complaint_text, department)

        try:
            response = self.llm_client.complete(
                prompt=prompt,
                system_prompt=self.DEFAULT_SYSTEM_PROMPT,
                temperature=kwargs.get("temperature", 0.3),
                max_tokens=kwargs.get("max_tokens", 2048)
            )
            chains = self._parse_response(response)

            # 保存到缓存
            if self._cache_enabled and chains:
                self._cache.set(
                    complaint_text=complaint_text,
                    chains=[c.to_dict() for c in chains],
                    department=department,
                    max_depth=self.max_depth
                )

            return chains
        except Exception as e:
            raise RuntimeError(f"因果链推理失败: {str(e)}") from e

    def _mock_trace(self, complaint_text: str, department: str) -> list[CausalityChain]:
        """生成模拟因果链（当无LLM时使用）

        Args:
            complaint_text: 投诉文本
            department: 被投诉科室

        Returns:
            模拟的 CausalityChain 列表
        """
        # 根据关键词简单判断类型
        text = complaint_text.lower()

        if any(k in text for k in ["等待", "排队", "时间", "久"]):
            chain = CausalityChain(
                level=0,
                effect=complaint_text,
                cause="就诊流程效率低",
                reasoning="从投诉内容判断，主要问题是就诊等待时间过长",
                upstream_chains=[
                    CausalityChain(
                        level=1,
                        effect="就诊流程效率低",
                        cause="科室人员配置不足",
                        reasoning="由于医生/护士数量与患者流量不匹配导致",
                        upstream_chains=[
                            CausalityChain(
                                level=2,
                                effect="科室人员配置不足",
                                cause="排班管理不合理",
                                reasoning="未根据患者流量峰值调整排班"
                            )
                        ]
                    )
                ]
            )
        elif any(k in text for k in ["态度", "服务", "不耐烦", "冷漠"]):
            chain = CausalityChain(
                level=0,
                effect=complaint_text,
                cause="医护人员服务态度差",
                reasoning="从投诉内容判断，主要问题是服务态度",
                upstream_chains=[
                    CausalityChain(
                        level=1,
                        effect="医护人员服务态度差",
                        cause="培训不足",
                        reasoning="对医护人员服务意识培训不到位",
                        upstream_chains=[
                            CausalityChain(
                                level=2,
                                effect="培训不足",
                                cause="绩效管理侧重业务量",
                                reasoning="绩效考核以业务量为主，服务质量权重较低"
                            )
                        ]
                    )
                ]
            )
        elif any(k in text for k in ["收费", "费用", "钱", "贵"]):
            chain = CausalityChain(
                level=0,
                effect=complaint_text,
                cause="费用收取不透明",
                reasoning="从投诉内容判断，主要问题是费用相关",
                upstream_chains=[
                    CausalityChain(
                        level=1,
                        effect="费用收取不透明",
                        cause="费用说明不清晰",
                        reasoning="患者对费用构成和医保报销比例不了解",
                        upstream_chains=[
                            CausalityChain(
                                level=2,
                                effect="费用说明不清晰",
                                cause="沟通流程缺失",
                                reasoning="缺乏标准化的费用告知流程"
                            )
                        ]
                    )
                ]
            )
        else:
            # 通用因果链
            chain = CausalityChain(
                level=0,
                effect=complaint_text,
                cause="服务流程存在缺陷",
                reasoning="从投诉内容分析，存在的问题可能涉及多个方面",
                upstream_chains=[
                    CausalityChain(
                        level=1,
                        effect="服务流程存在缺陷",
                        cause="管理制度不完善",
                        reasoning="相关流程缺乏明确的规范和监督",
                        upstream_chains=[
                            CausalityChain(
                                level=2,
                                effect="管理制度不完善",
                                cause="缺乏持续改进机制",
                                reasoning="未建立有效的服务质量反馈和改进机制"
                            )
                        ]
                    )
                ]
            )

        return [chain]

    def get_trace_depth(self, chains: list[CausalityChain]) -> int:
        """获取因果链的最大深度

        Args:
            chains: 因果链列表

        Returns:
            最大深度
        """
        if not chains:
            return 0

        def get_depth(chain: CausalityChain) -> int:
            if not chain.upstream_chains:
                return chain.level
            return max(get_depth(c) for c in chain.upstream_chains)

        return max(get_depth(c) for c in chains)

    def flatten_chains(self, chains: list[CausalityChain]) -> list[dict[str, Any]]:
        """将嵌套的因果链展平为列表

        Args:
            chains: 因果链列表

        Returns:
            展平后的因果链列表
        """
        result: list[dict[str, Any]] = []

        def flatten(chain: CausalityChain) -> None:
            result.append({
                "level": chain.level,
                "effect": chain.effect,
                "cause": chain.cause,
                "reasoning": chain.reasoning
            })
            for upstream in chain.upstream_chains:
                flatten(upstream)

        for chain in chains:
            flatten(chain)

        return result
