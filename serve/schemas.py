"""API 请求/响应 Pydantic 模型"""

from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


# ========== 统一文档 Schema ==========

class Document(BaseModel):
    """三类源归一后的统一文档"""
    doc_id: str
    source_type: str                     # news / policy / price
    source_name: str
    title: str
    url: str
    published_at: datetime
    fetched_at: datetime
    lang: str = "en"
    country: Optional[str] = None        # AU / CN / US ...
    commodity: list[str] = Field(default_factory=list)
    body: str
    content_hash: str = ""
    raw_payload: dict = Field(default_factory=dict)


# ========== 查询 ==========

class QueryRequest(BaseModel):
    query: str
    top_k: int = Field(default=5, ge=1, le=50)


class Citation(BaseModel):
    title: str
    url: str
    published_at: datetime
    snippet: str


class QueryResponse(BaseModel):
    answer: str
    citations: list[Citation]
    used_chunks: int
    filters_applied: dict = Field(default_factory=dict)


# ========== 健康检查 ==========

class HealthResponse(BaseModel):
    status: str
    collection: str
    doc_count: int
    qdrant_connected: bool
