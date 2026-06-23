"""采集 + 清洗 + 去重 + 分块 + 向量化 + 入库 — 编排入口"""

from __future__ import annotations

import argparse
import json
import os
import sys
from datetime import datetime, timezone

from config import settings
from pipeline.clean import clean_raw
from pipeline.chunk import chunk_document
from pipeline.dedup import exact_dedup, simhash_dedup
from pipeline.embed import get_embedder
from pipeline.sources.news import MiningNewsSource
from pipeline.sources.policy import PolicySource
from pipeline.sources.price import PriceSource
from pipeline.store import ensure_collection, get_client, upsert_chunks

DATA_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data")
RAW_DIR = os.path.join(DATA_DIR, "raw")
PROCESSED_DIR = os.path.join(DATA_DIR, "processed")


def save_raw(raw_docs, source_name: str, run_id: str):
    """原始数据落盘"""
    out_dir = os.path.join(RAW_DIR, source_name, run_id)
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "raw.jsonl")
    with open(path, "w", encoding="utf-8") as f:
        for doc in raw_docs:
            f.write(json.dumps({
                "source_type": doc.source_type,
                "source_name": doc.source_name,
                "title": doc.title,
                "url": doc.url,
                "published_at": doc.published_at.isoformat(),
                "fetched_at": doc.fetched_at.isoformat(),
                "body_raw": doc.body_raw[:500],
                "lang": doc.lang,
                "country": doc.country,
                "commodity": doc.commodity,
            }, ensure_ascii=False) + "\n")
    print(f"  raw → {path} ({len(raw_docs)} items)")

    # 也输出汇总统计
    summary_path = os.path.join(out_dir, "summary.json")
    with open(summary_path, "w", encoding="utf-8") as f:
        json.dump({
            "source_name": source_name,
            "total": len(raw_docs),
            "langs": {"en": sum(1 for d in raw_docs if d.lang == "en"),
                      "zh": sum(1 for d in raw_docs if d.lang == "zh")},
            "date_range": {
                "min": min(d.published_at for d in raw_docs).isoformat(),
                "max": max(d.published_at for d in raw_docs).isoformat(),
            },
        }, f, ensure_ascii=False, indent=2)


def run_pipeline(days: int = 30, use_mock: bool = False, use_real_embed: bool = False,
                 sources: list[str] | None = None):
    """主编排流程"""
    if sources is None:
        sources = ["news", "policy", "price"]

    run_id = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    print(f"=== Mining RAG Pipeline [{run_id}] ===")
    print(f"Sources: {sources} | Days: {days} | Mock: {use_mock} | Real embed: {use_real_embed}\n")

    # ── Step 1: 采集 ──
    all_raw = []
    source_map = {
        "news": MiningNewsSource(days=days, use_mock=use_mock),
        "policy": PolicySource(days=days, use_mock=use_mock),
        "price": PriceSource(days=days, use_mock=use_mock),
    }

    for name in sources:
        src = source_map[name]
        print(f"[1/7] Fetching {name} from {src.source_name} ...")
        raw_docs = list(src.fetch())
        print(f"       collected {len(raw_docs)} items")
        save_raw(raw_docs, name, run_id)
        all_raw.extend(raw_docs)

    print(f"\nTotal raw: {len(all_raw)} items\n")

    # ── Step 2: 清洗 ──
    print("[2/7] Cleaning & normalizing ...")
    clean_docs = []
    for raw in all_raw:
        doc = clean_raw(raw)
        if doc:
            clean_docs.append(doc)
    print(f"       {len(clean_docs)} valid documents (dropped {len(all_raw) - len(clean_docs)})")

    # ── Step 3: 去重 ──
    print("[3/7] Deduplicating ...")
    exact_deduped = exact_dedup(clean_docs)
    print(f"       exact dedup: {len(clean_docs)} → {len(exact_deduped)}")
    final = simhash_dedup(exact_deduped)
    print(f"       simhash dedup: {len(exact_deduped)} → {len(final)}")

    # 保存处理后数据
    processed_path = os.path.join(PROCESSED_DIR, f"docs_{run_id}.jsonl")
    os.makedirs(PROCESSED_DIR, exist_ok=True)
    with open(processed_path, "w", encoding="utf-8") as f:
        for doc in final:
            f.write(doc.model_dump_json() + "\n")
    print(f"       processed → {processed_path}")

    # ── Step 4: 分块 ──
    print("[4/7] Chunking ...")
    all_chunks = []
    for doc in final:
        chunks = chunk_document(doc)
        all_chunks.extend(chunks)
    print(f"       {len(all_chunks)} chunks from {len(final)} documents")

    # ── Step 5: Vectorize ──
    print("[5/7] Embedding ...")
    embedder = get_embedder(use_real=use_real_embed)
    texts = [c["body"] for c in all_chunks]
    embeddings = embedder.encode(texts)
    print(f"       {len(embeddings)} vectors (dim={embedder.dim})")

    # ── Step 6: Store ──
    print("[6/7] Storing to Qdrant ...")
    client = get_client()
    total_stored = 0
    if client is None:
        print("       WARNING: Qdrant unavailable (docker-compose up -d qdrant), skipping store")
    elif not ensure_collection(client, embedder.dim):
        print("       WARNING: collection creation failed, skipping store")
    else:
        total_stored = upsert_chunks(client, all_chunks, embeddings)
        print(f"       {total_stored} points upserted")

    # ── Step 7: Verify ──
    print("[7/7] Verifying ...")
    doc_count = 0
    if client:
        try:
            from pipeline.store import get_doc_count
            doc_count = get_doc_count(client)
        except Exception:
            pass
    print(f"       Qdrant collection '{settings.qdrant_collection}': {doc_count} points\n")

    print("=== Pipeline complete ===")
    print(f"  Raw: {len(all_raw)} | Clean: {len(clean_docs)} | Final: {len(final)} | Chunks: {len(all_chunks)} | Stored: {total_stored}")
    return {
        "raw": len(all_raw),
        "clean": len(clean_docs),
        "final": len(final),
        "chunks": len(all_chunks),
        "stored": total_stored,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Mining RAG Pipeline Runner")
    parser.add_argument("--days", type=int, default=30, help="Days to look back")
    parser.add_argument("--mock", action="store_true", default=True, help="Use mock data (default: True)")
    parser.add_argument("--no-mock", dest="mock", action="store_false", help="Attempt real fetch")
    parser.add_argument("--real-embed", action="store_true", default=False, help="Use real BGE-M3 embedding")
    parser.add_argument("--source", choices=["news", "policy", "price"], action="append",
                        help="Run specific source only (repeatable)")
    args = parser.parse_args()
    run_pipeline(days=args.days, use_mock=args.mock, use_real_embed=args.real_embed,
                 sources=args.source)
