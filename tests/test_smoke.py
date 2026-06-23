"""冒烟测试 — 能抓 1 条、能入 1 条、能查 1 次"""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest


class TestSmokeFetch:
    """测试三源各能采集至少 1 条"""

    def test_news_fetch(self):
        from pipeline.sources.news import MiningNewsSource
        src = MiningNewsSource(days=30, use_mock=True)
        docs = list(src.fetch())
        assert len(docs) > 0, "新闻源至少采集 1 条"
        assert all(d.source_type == "news" for d in docs)

    def test_policy_fetch(self):
        from pipeline.sources.policy import PolicySource
        src = PolicySource(days=30, use_mock=True)
        docs = list(src.fetch())
        assert len(docs) > 0, "政策源至少采集 1 条"
        assert all(d.source_type == "policy" for d in docs)

    def test_price_fetch(self):
        from pipeline.sources.price import PriceSource
        src = PriceSource(days=30, use_mock=True)
        docs = list(src.fetch())
        assert len(docs) > 0, "价格源至少采集 1 条"
        assert all(d.source_type == "price" for d in docs)


class TestSmokeClean:
    """测试清洗流程"""

    def test_clean_one(self):
        from datetime import datetime, timezone
        from pipeline.sources.base import RawDoc
        from pipeline.clean import clean_raw

        raw = RawDoc(
            source_type="news", source_name="mining.com",
            title="Test Article", url="https://example.com/1",
            published_at=datetime(2026, 6, 20, tzinfo=timezone.utc),
            fetched_at=datetime.now(timezone.utc),
            body_raw="<p>Lithium prices in Australia fell 5% this week.</p>",
            lang="en", commodity=["lithium"], country="AU",
        )
        doc = clean_raw(raw)
        assert doc is not None
        assert doc.source_type == "news"
        assert doc.commodity == ["lithium"]
        assert doc.country == "AU"
        assert "Lithium prices" in doc.body


class TestSmokeChunkDedup:
    """测试分块和去重"""

    def test_chunk_one(self):
        from datetime import datetime, timezone
        from serve.schemas import Document

        doc = Document(
            doc_id="test123",
            source_type="news", source_name="mining.com",
            title="Test", url="https://example.com/1",
            published_at=datetime.now(timezone.utc),
            fetched_at=datetime.now(timezone.utc),
            lang="en", body="Copper prices rose sharply. Supply concerns intensified. Demand strong.",
            content_hash="abc",
        )
        from pipeline.chunk import chunk_document
        chunks = chunk_document(doc)
        assert len(chunks) > 0

    def test_exact_dedup(self):
        from datetime import datetime, timezone
        from serve.schemas import Document
        from pipeline.dedup import exact_dedup

        docs = [
            Document(doc_id="a", source_type="news", source_name="x", title="T1",
                     url="http://1", published_at=datetime.now(timezone.utc),
                     fetched_at=datetime.now(timezone.utc), body="body1", lang="en"),
            Document(doc_id="a", source_type="news", source_name="x", title="T2",
                     url="http://2", published_at=datetime.now(timezone.utc),
                     fetched_at=datetime.now(timezone.utc), body="body2", lang="en"),
        ]
        result = exact_dedup(docs)
        assert len(result) == 1


class TestSmokeEmbed:
    """测试 embedding"""

    def test_hash_embedder(self):
        from pipeline.embed import HashFallbackEmbedder
        embedder = HashFallbackEmbedder(dim=128)
        vecs = embedder.encode(["hello", "hello", "world"])
        assert len(vecs) == 3
        assert len(vecs[0]) == 128
        # 相同文本产生相同向量
        assert vecs[0] == vecs[1]
        # 不同文本产生不同向量
        assert vecs[0] != vecs[2]


class TestSmokeQueryParser:
    """测试自然语言解析"""

    def test_chinese_query(self):
        from serve.query_parser import parse_filters
        filters = parse_filters("近7天澳洲锂出口政策有何变化")
        assert "time_since" in filters
        assert filters.get("country") == "AU"
        assert "lithium" in filters.get("commodity", [])

    def test_english_query(self):
        from serve.query_parser import parse_filters
        filters = parse_filters("what happened to copper prices in the last 3 days")
        assert "time_since" in filters
        assert "copper" in filters.get("commodity", [])
