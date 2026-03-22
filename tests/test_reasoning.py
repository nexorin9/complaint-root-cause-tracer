"""因果链推理模块单元测试"""

import json
from unittest.mock import MagicMock, patch

import pytest

from src.reasoning import CausalityChain, ChainOfThoughtEngine


class TestCausalityChain:
    """测试 CausalityChain 数据类"""

    def test_to_dict(self):
        """测试转换为字典"""
        chain = CausalityChain(
            level=0,
            effect="患者等待时间过长",
            cause="科室排队人数多",
            reasoning="分析得出"
        )
        result = chain.to_dict()

        assert result["level"] == 0
        assert result["effect"] == "患者等待时间过长"
        assert result["cause"] == "科室排队人数多"
        assert result["reasoning"] == "分析得出"
        assert result["upstream_chains"] == []

    def test_from_dict(self):
        """测试从字典创建实例"""
        data = {
            "level": 1,
            "effect": "科室排队人数多",
            "cause": "医生资源不足",
            "reasoning": "进一步分析"
        }
        chain = CausalityChain.from_dict(data)

        assert chain.level == 1
        assert chain.effect == "科室排队人数多"
        assert chain.cause == "医生资源不足"
        assert chain.reasoning == "进一步分析"

    def test_nested_from_dict(self):
        """测试嵌套因果链的字典创建"""
        data = {
            "level": 0,
            "effect": "患者投诉等待久",
            "cause": "排队时间长",
            "reasoning": "分析得出",
            "upstream_chains": [
                {
                    "level": 1,
                    "effect": "排队时间长",
                    "cause": "医生少",
                    "reasoning": "进一步分析",
                    "upstream_chains": [
                        {
                            "level": 2,
                            "effect": "医生少",
                            "cause": "排班不合理",
                            "reasoning": "根本原因"
                        }
                    ]
                }
            ]
        }
        chain = CausalityChain.from_dict(data)

        assert chain.level == 0
        assert len(chain.upstream_chains) == 1
        assert chain.upstream_chains[0].level == 1
        assert len(chain.upstream_chains[0].upstream_chains) == 1
        assert chain.upstream_chains[0].upstream_chains[0].level == 2

    def test_to_dict_with_upstream(self):
        """测试带上游链的字典转换"""
        upstream = CausalityChain(
            level=1,
            effect="中间问题",
            cause="上游原因",
            reasoning="reason"
        )
        chain = CausalityChain(
            level=0,
            effect="原始问题",
            cause="直接原因",
            reasoning="reason",
            upstream_chains=[upstream]
        )
        result = chain.to_dict()

        assert len(result["upstream_chains"]) == 1
        assert result["upstream_chains"][0]["level"] == 1


class TestChainOfThoughtEngine:
    """测试 ChainOfThoughtEngine 推理引擎"""

    def test_init_with_llm_client(self):
        """测试使用LLM客户端初始化"""
        mock_client = MagicMock()
        engine = ChainOfThoughtEngine(llm_client=mock_client)

        assert engine.llm_client is mock_client
        assert engine.max_depth == 3

    def test_init_with_max_depth(self):
        """测试自定义最大深度"""
        engine = ChainOfThoughtEngine(max_depth=5)

        assert engine.max_depth == 5

    def test_build_prompt(self):
        """测试prompt构建"""
        engine = ChainOfThoughtEngine()
        prompt = engine._build_prompt("患者等待时间过长", "内科")

        assert "患者等待时间过长" in prompt
        assert "内科" in prompt
        assert "5Why分析法" in prompt

    def test_build_prompt_without_department(self):
        """测试无科室信息的prompt构建"""
        engine = ChainOfThoughtEngine()
        prompt = engine._build_prompt("医生态度差")

        assert "医生态度差" in prompt
        assert "被投诉科室" not in prompt

    def test_parse_json_response(self):
        """测试JSON格式响应解析"""
        engine = ChainOfThoughtEngine()

        json_response = '''[
            {
                "level": 0,
                "effect": "患者等待时间长",
                "cause": "科室排队人多",
                "reasoning": "分析得出",
                "upstream_chains": []
            }
        ]'''

        chains = engine._parse_response(json_response)

        assert len(chains) == 1
        assert chains[0].level == 0
        assert chains[0].effect == "患者等待时间长"

    def test_parse_json_with_code_block(self):
        """测试带代码块的JSON响应解析"""
        engine = ChainOfThoughtEngine()

        response = '''好的，我来分析：

```json
[
    {
        "level": 0,
        "effect": "收费错误",
        "cause": "费用明细核对失误",
        "reasoning": "直接原因"
    }
]
```

以上就是分析结果。'''

        chains = engine._parse_response(response)

        assert len(chains) == 1
        assert chains[0].effect == "收费错误"

    def test_parse_invalid_json_fallback(self):
        """测试无效JSON的备用解析"""
        engine = ChainOfThoughtEngine()

        response = '''这个问题：
原因：系统故障
'''
        chains = engine._parse_response(response)

        # 备用解析可能返回空列表（因为格式不标准）
        assert isinstance(chains, list)

    def test_trace_with_mock_llm(self):
        """测试使用mock LLM进行追溯"""
        mock_client = MagicMock()
        mock_client.is_available.return_value = True

        mock_response = json.dumps([
            {
                "level": 0,
                "effect": "等待时间长",
                "cause": "人手不足",
                "reasoning": "分析得出"
            }
        ])
        mock_client.complete.return_value = mock_response

        engine = ChainOfThoughtEngine(llm_client=mock_client)
        chains = engine.trace("患者等待时间过长")

        assert len(chains) == 1
        assert chains[0].effect == "等待时间长"
        mock_client.complete.assert_called_once()

    def test_trace_without_llm_returns_mock(self):
        """测试无LLM时返回模拟结果"""
        engine = ChainOfThoughtEngine(llm_client=None)

        chains = engine.trace("患者等待时间过长")

        # 应该返回模拟的因果链
        assert len(chains) == 1
        assert chains[0].level == 0

    def test_mock_trace_waiting_complaint(self):
        """测试模拟追溯-等待类投诉"""
        engine = ChainOfThoughtEngine()

        chains = engine._mock_trace("患者等待时间过长", "内科")

        assert len(chains) == 1
        assert "等待" in chains[0].effect or "流程" in chains[0].cause
        assert len(chains[0].upstream_chains) > 0

    def test_mock_trace_attitude_complaint(self):
        """测试模拟追溯-态度类投诉"""
        engine = ChainOfThoughtEngine()

        chains = engine._mock_trace("医生态度差", "外科")

        assert len(chains) == 1
        assert "态度" in chains[0].cause or "培训" in str(chains[0].to_dict())

    def test_mock_trace_fee_complaint(self):
        """测试模拟追溯-费用类投诉"""
        engine = ChainOfThoughtEngine()

        chains = engine._mock_trace("收费太贵", "收费处")

        assert len(chains) == 1
        assert "费用" in chains[0].cause or "收费" in chains[0].effect

    def test_get_trace_depth(self):
        """测试获取因果链深度"""
        engine = ChainOfThoughtEngine()

        chain = CausalityChain(
            level=0,
            effect="问题",
            cause="原因",
            upstream_chains=[
                CausalityChain(
                    level=1,
                    effect="原因",
                    cause="更深原因",
                    upstream_chains=[
                        CausalityChain(
                            level=2,
                            effect="更深",
                            cause="根因",
                            reasoning=""
                        )
                    ]
                )
            ]
        )

        depth = engine.get_trace_depth([chain])

        assert depth == 2

    def test_get_trace_depth_empty(self):
        """测试空因果链的深度"""
        engine = ChainOfThoughtEngine()

        depth = engine.get_trace_depth([])

        assert depth == 0

    def test_flatten_chains(self):
        """测试因果链展平"""
        engine = ChainOfThoughtEngine()

        chains = [
            CausalityChain(
                level=0,
                effect="问题1",
                cause="原因1",
                reasoning="reason",
                upstream_chains=[
                    CausalityChain(
                        level=1,
                        effect="问题2",
                        cause="原因2",
                        reasoning="reason"
                    )
                ]
            )
        ]

        flat = engine.flatten_chains(chains)

        assert len(flat) == 2
        assert flat[0]["level"] == 0
        assert flat[1]["level"] == 1

    def test_flatten_chains_empty(self):
        """测试空因果链展平"""
        engine = ChainOfThoughtEngine()

        flat = engine.flatten_chains([])

        assert len(flat) == 0


class TestSystemPrompt:
    """测试系统提示词"""

    def test_system_prompt_contains_5why(self):
        """测试系统提示包含5Why说明"""
        assert "5Why" in ChainOfThoughtEngine.DEFAULT_SYSTEM_PROMPT
        assert "分析法" in ChainOfThoughtEngine.DEFAULT_SYSTEM_PROMPT

    def test_system_prompt_contains_format(self):
        """测试系统提示包含格式要求"""
        assert "JSON" in ChainOfThoughtEngine.DEFAULT_SYSTEM_PROMPT
        assert "level" in ChainOfThoughtEngine.DEFAULT_SYSTEM_PROMPT

    def test_system_prompt_contains_dimensions(self):
        """测试系统提示包含分析维度"""
        assert "流程问题" in ChainOfThoughtEngine.DEFAULT_SYSTEM_PROMPT
        assert "系统问题" in ChainOfThoughtEngine.DEFAULT_SYSTEM_PROMPT
        assert "人员问题" in ChainOfThoughtEngine.DEFAULT_SYSTEM_PROMPT
        assert "管理问题" in ChainOfThoughtEngine.DEFAULT_SYSTEM_PROMPT
