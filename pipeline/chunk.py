"""分块 — 新闻/政策按语义段，价格按记录文本化"""

from __future__ import annotations

import re

from serve.schemas import Document


SPLIT_PATTERN = re.compile(r"(?<=[。！？\n])\s*|(?<=\.)\s+(?=[A-Z])")


def chunk_document(doc: Document, max_chars: int = 800, overlap: int = 100) -> list[dict]:
    """将 Document.body 分块，返回 chunk 列表"""
    if doc.source_type == "price":
        # 价格已是结构化文本，直接整段
        return [_make_chunk(doc, doc.body, 0)]

    # 按标点/段落分句
    sentences = _split_sentences(doc.body)

    chunks = []
    current = ""
    idx = 0
    for sent in sentences:
        if len(current) + len(sent) > max_chars and current:
            chunks.append(_make_chunk(doc, current.strip(), idx, overlap))
            idx += 1
            # overlap: 保留上一段末尾
            if len(current) > overlap:
                current = current[-overlap:] + sent
            else:
                current = sent
        else:
            current += sent

    if current.strip():
        chunks.append(_make_chunk(doc, current.strip(), idx))

    return chunks


def _split_sentences(text: str) -> list[str]:
    """把正文拆为句子列表"""
    parts = re.split(r'(?<=[。！？\n])\s*', text)
    # 对英文进一步拆分
    result = []
    for part in parts:
        sub = re.split(r'(?<=\.)\s+(?=[A-Z])', part)
        result.extend(s for s in sub if s.strip())
    return result


def _make_chunk(doc: Document, text: str, chunk_idx: int, overlap: int = 0) -> dict:
    return {
        "chunk_id": f"{doc.doc_id}_c{chunk_idx}",
        "doc_id": doc.doc_id,
        "source_type": doc.source_type,
        "source_name": doc.source_name,
        "title": doc.title,
        "url": doc.url,
        "published_at": doc.published_at.isoformat(),
        "lang": doc.lang,
        "country": doc.country,
        "commodity": doc.commodity,
        "body": text,
        "chunk_idx": chunk_idx,
    }
