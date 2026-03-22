"""缓存模块单元测试"""

import json
import os
import tempfile
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest

from src.cache import (
    CacheEntry,
    LLMCache,
    get_cache,
    reset_cache,
)


class TestCacheEntry:
    """CacheEntry 数据类测试"""

    def test_to_dict(self):
        """测试转换为字典"""
        entry = CacheEntry(
            key="test_key",
            chains=[{"level": 0, "effect": "test", "cause": "cause", "reasoning": "reason"}],
            department="内科",
            created_at=datetime(2024, 1, 1, 12, 0, 0),
            hit_count=5
        )

        result = entry.to_dict()

        assert result["key"] == "test_key"
        assert result["department"] == "内科"
        assert result["hit_count"] == 5
        assert len(result["chains"]) == 1

    def test_from_dict(self):
        """测试从字典创建"""
        data = {
            "key": "test_key",
            "chains": [{"level": 0, "effect": "test", "cause": "cause", "reasoning": "reason"}],
            "department": "外科",
            "created_at": "2024-01-01T12:00:00",
            "hit_count": 10
        }

        entry = CacheEntry.from_dict(data)

        assert entry.key == "test_key"
        assert entry.department == "外科"
        assert entry.hit_count == 10
        assert len(entry.chains) == 1


class TestLLMCache:
    """LLM缓存测试"""

    def setup_method(self):
        """每个测试方法前创建临时缓存目录"""
        self.temp_dir = tempfile.mkdtemp()
        self.cache = LLMCache(cache_dir=self.temp_dir, enabled=True)

    def teardown_method(self):
        """每个测试方法后清理"""
        if self.cache.cache_dir.exists():
            for f in self.cache.cache_dir.glob("*.json"):
                f.unlink()
            self.cache.cache_dir.rmdir()

    def test_compute_key(self):
        """测试缓存键计算"""
        key1 = self.cache._compute_key("投诉文本1", "内科", 3)
        key2 = self.cache._compute_key("投诉文本2", "内科", 3)
        key3 = self.cache._compute_key("投诉文本1", "外科", 3)
        key4 = self.cache._compute_key("投诉文本1", "内科", 3)

        # 相同输入应产生相同键
        assert key1 == key4
        # 不同输入应产生不同键
        assert key1 != key2
        assert key1 != key3
        # 键长度应为16
        assert len(key1) == 16

    def test_set_and_get(self):
        """测试缓存设置和获取"""
        complaint_text = "患者等待时间过长"
        chains = [
            {"level": 0, "effect": "等待时间长", "cause": "流程效率低", "reasoning": "分析"}
        ]

        # 设置缓存
        self.cache.set(complaint_text, chains, "内科", 3)

        # 获取缓存
        cached = self.cache.get(complaint_text, "内科", 3)

        assert cached is not None
        assert len(cached) == 1
        assert cached[0]["effect"] == "等待时间长"

    def test_cache_miss(self):
        """测试缓存未命中"""
        cached = self.cache.get("不存在的投诉", "未知科室", 3)
        assert cached is None

    def test_cache_disabled(self):
        """测试缓存禁用"""
        disabled_cache = LLMCache(cache_dir=self.temp_dir, enabled=False)

        # 禁用状态下 set 不应生效
        disabled_cache.set("test", [{"level": 0}], "科室", 3)
        cached = disabled_cache.get("test", "科室", 3)

        assert cached is None

    def test_invalidate(self):
        """测试缓存失效"""
        self.cache.set("投诉", [{"level": 0}], "科室", 3)

        # 验证缓存存在
        assert self.cache.get("投诉", "科室", 3) is not None

        # 使缓存失效
        result = self.cache.invalidate("投诉", "科室", 3)

        assert result is True
        assert self.cache.get("投诉", "科室", 3) is None

    def test_clear(self):
        """测试清空缓存"""
        self.cache.set("投诉1", [{"level": 0}], "科室1", 3)
        self.cache.set("投诉2", [{"level": 0}], "科室2", 3)

        count = self.cache.clear()

        assert count >= 2
        assert self.cache.get("投诉1", "科室1", 3) is None

    def test_clean_expired(self):
        """测试清理过期缓存"""
        # 创建缓存并手动修改创建时间
        self.cache.set("test", [{"level": 0}], "科室", 3)

        # 获取缓存文件并修改时间
        key = self.cache._compute_key("test", "科室", 3)
        cache_file = self.cache.cache_dir / f"{key}.json"

        with open(cache_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        # 设置为31天前
        old_date = datetime.now() - timedelta(days=31)
        data["created_at"] = old_date.isoformat()

        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(data, f)

        # 清理过期缓存
        expired_count = self.cache.clean_expired()

        assert expired_count >= 1

    def test_get_stats(self):
        """测试获取统计信息"""
        self.cache.set("test1", [{"level": 0}], "科室1", 3)
        self.cache.get("test1", "科室1", 3)  # 命中
        self.cache.get("test2", "科室2", 3)  # 未命中

        stats = self.cache.get_stats()

        assert stats["enabled"] is True
        assert stats["hits"] == 1
        assert stats["misses"] == 1
        assert stats["saves"] >= 1
        assert stats["hit_rate_percent"] == 50.0

    def test_reset_stats(self):
        """测试重置统计"""
        self.cache.get("nonexistent", "科室", 3)
        self.cache.reset_stats()

        stats = self.cache.get_stats()

        assert stats["hits"] == 0
        assert stats["misses"] == 0

    def test_thread_safety(self):
        """测试线程安全"""
        errors = []

        def worker(cache: LLMCache, idx: int):
            try:
                cache.set(f"投诉{idx}", [{"level": idx}], "科室", 3)
                cache.get(f"投诉{idx}", "科室", 3)
            except Exception as e:
                errors.append(e)

        threads = []
        for i in range(10):
            t = threading.Thread(target=worker, args=(self.cache, i))
            threads.append(t)
            t.start()

        for t in threads:
            t.join()

        assert len(errors) == 0


class TestGlobalCache:
    """全局缓存实例测试"""

    def setup_method(self):
        """重置全局缓存"""
        reset_cache()

    def test_get_cache_creates_instance(self):
        """测试获取缓存实例（单例）"""
        cache1 = get_cache(enabled=True)
        cache2 = get_cache()

        assert cache1 is cache2  # 应该是同一个实例

    def test_get_cache_with_disabled(self):
        """测试禁用缓存"""
        cache = get_cache(enabled=False)
        cache.set("test", [{"level": 0}], "科室", 3)

        assert cache.get("test", "科室", 3) is None

    def test_reset_cache(self):
        """测试重置全局缓存"""
        cache1 = get_cache()
        cache1.set("test", [{"level": 0}], "科室", 3)

        reset_cache()
        cache2 = get_cache()

        assert cache1 is not cache2  # 应该是新实例


class TestCacheIntegration:
    """缓存集成测试"""

    def setup_method(self):
        """每个测试前创建临时缓存"""
        self.temp_dir = tempfile.mkdtemp()
        self.cache = LLMCache(cache_dir=self.temp_dir, enabled=True)

    def teardown_method(self):
        """清理"""
        self.cache.clear()
        if self.cache.cache_dir.exists():
            for f in self.cache.cache_dir.glob("*.json"):
                f.unlink()
            try:
                self.cache.cache_dir.rmdir()
            except Exception:
                pass

    def test_disk_cache_persistence(self):
        """测试磁盘缓存持久化"""
        chains = [
            {"level": 0, "effect": "等待", "cause": "流程", "reasoning": "reason"}
        ]

        # 设置缓存
        self.cache.set("测试投诉", chains, "内科", 3)

        # 创建新的缓存实例（模拟重启）
        new_cache = LLMCache(cache_dir=self.temp_dir, enabled=True)

        # 应该能从磁盘读取
        cached = new_cache.get("测试投诉", "内科", 3)
        assert cached is not None
        assert cached[0]["effect"] == "等待"

    def test_hit_count_persistence(self):
        """测试命中计数持久化"""
        self.cache.set("投诉", [{"level": 0}], "科室", 3)

        # 模拟多次读取
        for _ in range(5):
            self.cache.get("投诉", "科室", 3)

        # 创建新实例
        new_cache = LLMCache(cache_dir=self.temp_dir, enabled=True)

        # 新实例首次 get 应该命中（从磁盘加载）
        result = new_cache.get("投诉", "科室", 3)
        assert result is not None
        assert result[0]["level"] == 0

        # 再次 get 应该命中（从内存加载）
        result2 = new_cache.get("投诉", "科室", 3)
        assert result2 is not None

        # 新实例的 stats 是独立的，统计在这之后发生的命中
        stats = new_cache.get_stats()
        # 2次 get 在新实例中进行
        assert stats["hits"] == 2
