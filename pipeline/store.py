"""Qdrant 写入 — collection 管理 + payload + 向量"""

from __future__ import annotations

from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    PointStruct,
    VectorParams,
)

from config import settings


COLLECTION_NAME = settings.qdrant_collection


def get_client() -> QdrantClient | None:
    try:
        return QdrantClient(host=settings.qdrant_host, port=settings.qdrant_port, timeout=5)
    except Exception:
        return None


def ensure_collection(client: QdrantClient, vector_dim: int) -> bool:
    """创建 collection（如不存在），返回是否成功"""
    try:
        collections = [c.name for c in client.get_collections().collections]
        if COLLECTION_NAME in collections:
            return True
        client.create_collection(
            collection_name=COLLECTION_NAME,
            vectors_config=VectorParams(size=vector_dim, distance=Distance.COSINE),
        )
        return True
    except Exception:
        return False


def upsert_chunks(
    client: QdrantClient,
    chunks: list[dict],
    embeddings: list[list[float]],
    batch_size: int = 100,
) -> int:
    """批量写入 chunk 向量到 Qdrant"""
    points = []
    for chunk, vector in zip(chunks, embeddings):
        # 计算 epoch 数值用于范围过滤
        try:
            from datetime import datetime
            ts = datetime.fromisoformat(chunk["published_at"])
            epoch = ts.timestamp()
        except Exception:
            epoch = 0.0

        points.append(PointStruct(
            id=chunk["chunk_id"],
            vector=vector,
            payload={
                "doc_id": chunk["doc_id"],
                "source_type": chunk["source_type"],
                "source_name": chunk["source_name"],
                "title": chunk["title"],
                "url": chunk["url"],
                "published_at": chunk["published_at"],
                "published_at_epoch": epoch,
                "lang": chunk["lang"],
                "country": chunk.get("country"),
                "commodity": chunk.get("commodity", []),
                "body": chunk["body"],
                "chunk_idx": chunk["chunk_idx"],
            },
        ))

    total = 0
    for i in range(0, len(points), batch_size):
        batch = points[i:i + batch_size]
        client.upsert(collection_name=COLLECTION_NAME, points=batch, wait=True)
        total += len(batch)
    return total


def get_doc_count(client: QdrantClient) -> int:
    """返回 collection 中文档数"""
    info = client.get_collection(COLLECTION_NAME)
    return info.points_count if info else 0
