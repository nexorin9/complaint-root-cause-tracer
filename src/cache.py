"""LLM响应缓存模块 - 基于投诉文本hash缓存因果链结果"""

import hashlib
import json
import threading
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from src.logger import get_logger

logger = get_logger()


@dataclass
class CacheEntry:
    """缓存条目

    属性:
        key: 缓存键（投诉文本hash）
        chains: 因果链列表（序列化后的字典）
        department: 科室
        created_at: 创建时间
        hit_count: 命中次数
    """
    key: str
    chains: list[dict[str, Any]]
    department: str
    created_at: datetime = field(default_factory=datetime.now)
    hit_count: int = 0

    def to_dict(self) -> dict:
        """转换为字典"""
        return {
            "key": self.key,
            "chains": self.chains,
            "department": self.department,
            "created_at": self.created_at.isoformat(),
            "hit_count": self.hit_count
        }

    @classmethod
    def from_dict(cls, data: dict) -> "CacheEntry":
        """从字典创建缓存条目"""
        return cls(
            key=data["key"],
            chains=data["chains"],
            department=data.get("department", ""),
            created_at=datetime.fromisoformat(data["created_at"]),
            hit_count=data.get("hit_count", 0)
        )


class LLMCache:
    """LLM响应缓存管理器

    基于投诉文本的hash存储因果链结果，避免重复调用LLM API。
    """

    DEFAULT_CACHE_DIR = "data/.cache"
    DEFAULT_MAX_AGE_DAYS = 30

    def __init__(
        self,
        cache_dir: str | None = None,
        max_age_days: int = DEFAULT_MAX_AGE_DAYS,
        enabled: bool = True
    ):
        """初始化缓存管理器

        Args:
            cache_dir: 缓存目录路径
            max_age_days: 缓存最大保存天数
            enabled: 是否启用缓存
        """
        self.cache_dir = Path(cache_dir) if cache_dir else Path(self.DEFAULT_CACHE_DIR)
        self.max_age_days = max_age_days
        self.enabled = enabled
        self._lock = threading.RLock()
        self._memory_cache: dict[str, CacheEntry] = {}
        self._stats = {
            "hits": 0,
            "misses": 0,
            "saves": 0,
            "errors": 0
        }

        if self.enabled:
            self._ensure_cache_dir()

    def _ensure_cache_dir(self) -> None:
        """确保缓存目录存在"""
        try:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            logger.warning(f"无法创建缓存目录 {self.cache_dir}: {e}")
            self.enabled = False

    def _compute_key(self, complaint_text: str, department: str = "", max_depth: int = 3) -> str:
        """计算缓存键

        Args:
            complaint_text: 投诉文本
            department: 科室
            max_depth: 最大追溯深度

        Returns:
            缓存键（SHA256 hash的前16位）
        """
        content = f"{complaint_text}|{department}|{max_depth}"
        hash_obj = hashlib.sha256(content.encode("utf-8"))
        return hash_obj.hexdigest()[:16]

    def get(self, complaint_text: str, department: str = "", max_depth: int = 3) -> list[dict[str, Any]] | None:
        """获取缓存的因果链

        Args:
            complaint_text: 投诉文本
            department: 科室
            max_depth: 最大追溯深度

        Returns:
            缓存的因果链列表，如果缓存未命中则返回None
        """
        if not self.enabled:
            return None

        key = self._compute_key(complaint_text, department, max_depth)

        with self._lock:
            # 优先从内存缓存获取
            if key in self._memory_cache:
                entry = self._memory_cache[key]
                entry.hit_count += 1
                self._stats["hits"] += 1
                logger.debug(f"缓存命中（内存）: {key}")
                return entry.chains

            # 尝试从磁盘缓存加载
            cache_file = self.cache_dir / f"{key}.json"
            if cache_file.exists():
                try:
                    with open(cache_file, encoding="utf-8") as f:
                        data = json.load(f)
                    entry = CacheEntry.from_dict(data)
                    entry.hit_count += 1
                    self._memory_cache[key] = entry
                    self._stats["hits"] += 1
                    logger.debug(f"缓存命中（磁盘）: {key}")
                    return entry.chains
                except Exception as e:
                    logger.warning(f"读取缓存文件失败 {cache_file}: {e}")
                    self._stats["errors"] += 1

            self._stats["misses"] += 1
            return None

    def set(
        self,
        complaint_text: str,
        chains: list[dict[str, Any]],
        department: str = "",
        max_depth: int = 3
    ) -> None:
        """保存因果链到缓存

        Args:
            complaint_text: 投诉文本
            chains: 因果链列表（字典形式）
            department: 科室
            max_depth: 最大追溯深度
        """
        if not self.enabled:
            return

        key = self._compute_key(complaint_text, department, max_depth)
        entry = CacheEntry(
            key=key,
            chains=chains,
            department=department
        )

        with self._lock:
            # 保存到内存缓存
            self._memory_cache[key] = entry

            # 保存到磁盘缓存
            cache_file = self.cache_dir / f"{key}.json"
            try:
                with open(cache_file, "w", encoding="utf-8") as f:
                    json.dump(entry.to_dict(), f, ensure_ascii=False, indent=2)
                self._stats["saves"] += 1
                logger.debug(f"缓存保存: {key}")
            except Exception as e:
                logger.warning(f"保存缓存文件失败 {cache_file}: {e}")
                self._stats["errors"] += 1

    def invalidate(self, complaint_text: str, department: str = "", max_depth: int = 3) -> bool:
        """使缓存失效

        Args:
            complaint_text: 投诉文本
            department: 科室
            max_depth: 最大追溯深度

        Returns:
            是否成功使缓存失效
        """
        key = self._compute_key(complaint_text, department, max_depth)

        with self._lock:
            # 从内存缓存删除
            if key in self._memory_cache:
                del self._memory_cache[key]

            # 从磁盘缓存删除
            cache_file = self.cache_dir / f"{key}.json"
            if cache_file.exists():
                try:
                    cache_file.unlink()
                    logger.debug(f"缓存失效: {key}")
                    return True
                except Exception as e:
                    logger.warning(f"删除缓存文件失败 {cache_file}: {e}")

            return False

    def clear(self) -> int:
        """清空所有缓存

        Returns:
            清空的缓存条目数量
        """
        count = 0

        with self._lock:
            # 清空内存缓存
            count = len(self._memory_cache)
            self._memory_cache.clear()

            # 清空磁盘缓存
            if self.cache_dir.exists():
                for cache_file in self.cache_dir.glob("*.json"):
                    try:
                        cache_file.unlink()
                        count += 1
                    except Exception as e:
                        logger.warning(f"删除缓存文件失败 {cache_file}: {e}")

        logger.info(f"已清空 {count} 条缓存")
        return count

    def clean_expired(self) -> int:
        """清理过期缓存

        Returns:
            清理的过期条目数量
        """
        if not self.enabled:
            return 0

        expired_count = 0
        now = datetime.now()

        with self._lock:
            # 清理内存缓存中的过期条目
            expired_keys = [
                key for key, entry in self._memory_cache.items()
                if (now - entry.created_at).days > self.max_age_days
            ]
            for key in expired_keys:
                del self._memory_cache[key]
                expired_count += 1

            # 清理磁盘缓存中的过期文件
            if self.cache_dir.exists():
                for cache_file in self.cache_dir.glob("*.json"):
                    try:
                        with open(cache_file, encoding="utf-8") as f:
                            data = json.load(f)
                        created_at = datetime.fromisoformat(data["created_at"])
                        if (now - created_at).days > self.max_age_days:
                            cache_file.unlink()
                            expired_count += 1
                    except Exception:
                        # 忽略无法读取的文件
                        pass

        if expired_count > 0:
            logger.info(f"已清理 {expired_count} 条过期缓存")

        return expired_count

    def get_stats(self) -> dict[str, Any]:
        """获取缓存统计信息

        Returns:
            缓存统计数据
        """
        with self._lock:
            total = self._stats["hits"] + self._stats["misses"]
            hit_rate = (
                round(self._stats["hits"] / total * 100, 2)
                if total > 0 else 0
            )

            return {
                "enabled": self.enabled,
                "hits": self._stats["hits"],
                "misses": self._stats["misses"],
                "saves": self._stats["saves"],
                "errors": self._stats["errors"],
                "total_requests": total,
                "hit_rate_percent": hit_rate,
                "memory_cache_size": len(self._memory_cache),
                "disk_cache_files": len(list(self.cache_dir.glob("*.json"))) if self.cache_dir.exists() else 0,
                "cache_dir": str(self.cache_dir)
            }

    def reset_stats(self) -> None:
        """重置统计数据"""
        with self._lock:
            self._stats = {
                "hits": 0,
                "misses": 0,
                "saves": 0,
                "errors": 0
            }


# 全局缓存实例
_global_cache: LLMCache | None = None
_cache_lock = threading.Lock()


def get_cache(
    cache_dir: str | None = None,
    enabled: bool = True
) -> LLMCache:
    """获取全局缓存实例（单例模式）

    Args:
        cache_dir: 缓存目录路径
        enabled: 是否启用缓存

    Returns:
        缓存实例
    """
    global _global_cache

    with _cache_lock:
        if _global_cache is None:
            _global_cache = LLMCache(cache_dir=cache_dir, enabled=enabled)
        return _global_cache


def reset_cache() -> None:
    """重置全局缓存实例"""
    global _global_cache

    with _cache_lock:
        if _global_cache is not None:
            _global_cache.clear()
            _global_cache = None
