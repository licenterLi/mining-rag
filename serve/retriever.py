"""混合检索 — 向量召回 + payload 过滤 + 时间窗"""

from __future__ import annotations

from datetime import datetime, timezone

from qdrant_client.models import FieldCondition, Filter, MatchAny, MatchValue, Range

from config import settings
from pipeline.embed import get_embedder
from pipeline.store import get_client


def hybrid_search(
    query: str,
    top_k: int = 5,
    filters: dict | None = None,
    use_real_embed: bool = False,
) -> list[dict]:
    """向量 + 元数据混合检索"""
    client = get_client()
    if client is None:
        return []  # Qdrant 不可用

    embedder = get_embedder(use_real=use_real_embed)

    # 生成查询向量
    query_vector = embedder.encode([query])[0]

    # 构建 Qdrant payload 过滤条件
    must_conditions = []
    if filters:
        if "source_type" in filters:
            must_conditions.append(FieldCondition(
                key="source_type", match=MatchValue(value=filters["source_type"])))

        if "country" in filters:
            must_conditions.append(FieldCondition(
                key="country", match=MatchValue(value=filters["country"])))

        if "commodity" in filters and filters["commodity"]:
            must_conditions.append(FieldCondition(
                key="commodity", match=MatchAny(any=filters["commodity"])))

        if "time_since" in filters:
            # 转为 epoch 数值用于 Qdrant Range 过滤
            try:
                ts = datetime.fromisoformat(filters["time_since"])
                must_conditions.append(FieldCondition(
                    key="published_at_epoch",
                    range=Range(gte=ts.timestamp())))
            except (ValueError, TypeError):
                pass

    qdrant_filter = Filter(must=must_conditions) if must_conditions else None

    # 搜索 (使用 query_points API)
    try:
        results = client.query_points(
            collection_name=settings.qdrant_collection,
            query=query_vector,
            query_filter=qdrant_filter,
            limit=top_k,
            with_payload=True,
        )
    except Exception:
        return []

    # 整理结果
    hits = []
    for r in results.points:
        p = r.payload or {}
        hits.append({
            "chunk_id": r.id,
            "score": r.score,
            "doc_id": p.get("doc_id", ""),
            "source_type": p.get("source_type", ""),
            "source_name": p.get("source_name", ""),
            "title": p.get("title", ""),
            "url": p.get("url", ""),
            "published_at": p.get("published_at", ""),
            "lang": p.get("lang", "en"),
            "country": p.get("country"),
            "commodity": p.get("commodity", []),
            "body": p.get("body", ""),
        })
    return hits
