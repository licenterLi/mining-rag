"""Source 抽象基类 — 所有数据源统一接口"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Iterable


@dataclass
class RawDoc:
    """采集原始文档 — 各源统一产出此结构后再清洗"""
    source_type: str          # news / policy / price
    source_name: str          # mining.com / DISR / LME ...
    title: str
    url: str
    published_at: datetime
    fetched_at: datetime
    body_raw: str             # 原始正文/HTML，清洗前
    lang: str = ""            # 清洗后填充
    country: str | None = None
    commodity: list[str] = field(default_factory=list)
    raw_meta: dict = field(default_factory=dict)  # 源特有字段


class Source(ABC):
    """数据源抽象基类，所有采集器继承此"""

    @abstractmethod
    def fetch(self) -> Iterable[RawDoc]:
        """采集数据，返回 RawDoc 迭代器"""
        ...

    @property
    @abstractmethod
    def source_type(self) -> str:
        """返回 'news' | 'policy' | 'price'"""
        ...

    @property
    @abstractmethod
    def source_name(self) -> str:
        """返回 'mining.com' | 'DISR' | 'LME' ..."""
        ...
