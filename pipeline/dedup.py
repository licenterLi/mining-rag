"""去重 — 精确去重(doc_id) + SimHash 近重去重"""

from __future__ import annotations

import hashlib
from collections import defaultdict

from datasketch import MinHash, MinHashLSH

from serve.schemas import Document


def exact_dedup(docs: list[Document]) -> list[Document]:
    """按 doc_id 精确去重，保留首条"""
    seen: set[str] = set()
    result = []
    for doc in docs:
        if doc.doc_id not in seen:
            seen.add(doc.doc_id)
            result.append(doc)
    return result


def simhash_dedup(docs: list[Document], threshold: float = 0.95) -> list[Document]:
    """MinHash 近重去重 — 检测 content_hash 相似的文档"""
    if len(docs) < 2:
        return docs

    # 按 source_type 分组做近重检测，跨源不去重
    groups: dict[str, list[Document]] = defaultdict(list)
    for doc in docs:
        groups[doc.source_type].append(doc)

    keep: list[Document] = []
    for _source_type, group in groups.items():
        if len(group) < 2:
            keep.extend(group)
            continue

        lsh = MinHashLSH(threshold=threshold, num_perm=128)
        minhashes: dict[str, MinHash] = {}

        for doc in group:
            m = MinHash(num_perm=128)
            # 用 3-gram 构建 MinHash
            text = doc.body.lower()
            for i in range(len(text) - 2):
                m.update(text[i:i + 3].encode("utf-8"))
            minhashes[doc.doc_id] = m
            lsh.insert(doc.doc_id, m)

        # 贪心去重
        kept_ids: set[str] = set()
        removed_ids: set[str] = set()

        for doc in group:
            if doc.doc_id in removed_ids:
                continue
            kept_ids.add(doc.doc_id)
            # 查询相似文档
            similars = lsh.query(minhashes[doc.doc_id])
            for sim_id in similars:
                if sim_id != doc.doc_id:
                    removed_ids.add(sim_id)

        keep.extend(d for d in group if d.doc_id in kept_ids)

    return keep
