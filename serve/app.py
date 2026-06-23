"""FastAPI 应用 — /query /health"""

from __future__ import annotations

from fastapi import FastAPI

from pipeline.store import get_client, get_doc_count
from serve.query_parser import parse_filters
from serve.rag import generate_answer
from serve.retriever import hybrid_search
from serve.schemas import Citation, HealthResponse, QueryRequest, QueryResponse

app = FastAPI(
    title="Mining RAG API",
    description="矿业三源聚合 RAG — 新闻/政策/价格 自然语言查询",
    version="0.1.0",
)


@app.get("/health", response_model=HealthResponse)
def health():
    """健康检查"""
    try:
        client = get_client()
        doc_count = get_doc_count(client) if client else 0
        qdrant_ok = client is not None
    except Exception:
        doc_count = 0
        qdrant_ok = False

    return HealthResponse(
        status="ok" if qdrant_ok else "degraded",
        collection="mining_docs",
        doc_count=doc_count,
        qdrant_connected=qdrant_ok,
    )


@app.post("/query", response_model=QueryResponse)
def query(req: QueryRequest):
    """自然语言查询"""
    # 1. 解析过滤条件
    filters = parse_filters(req.query)

    # 2. 混合检索
    hits = hybrid_search(query=req.query, top_k=req.top_k, filters=filters)

    # 3. LLM 生成
    answer = generate_answer(req.query, hits)

    # 4. 构建引用
    citations = []
    for h in hits:
        citations.append(Citation(
            title=h["title"],
            url=h["url"],
            published_at=h["published_at"],
            snippet=h["body"][:200],
        ))

    return QueryResponse(
        answer=answer,
        citations=citations,
        used_chunks=len(hits),
        filters_applied=filters,
    )
