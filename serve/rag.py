"""Prompt 拼装 + LLM 调用 + 引用抽取"""

from __future__ import annotations

from config import settings


SYSTEM_PROMPT = """You are a mining industry analyst assistant. Answer the user's question based ONLY on the provided search results.

Rules:
1. Base your answer strictly on the provided snippets. Do not fabricate information.
2. Cite every claim with [1], [2], etc. corresponding to the snippet numbers.
3. If the snippets don't contain enough information, say so explicitly.
4. Keep answers concise and professional.
5. When discussing prices, always include the date and unit.
6. Distinguish between facts from sources and your own analysis."""


def build_prompt(query: str, chunks: list[dict]) -> str:
    """拼装 prompt"""
    context_parts = []
    for i, c in enumerate(chunks):
        context_parts.append(
            f"[{i + 1}] ({c['source_type']} | {c['source_name']} | {c['published_at'][:10]})\n"
            f"{c['body']}"
        )
    context = "\n\n".join(context_parts)

    return f"""Search results:
{context}

User question: {query}

Please answer the question based on the above search results. Include citations like [1], [2]."""


def generate_answer(query: str, chunks: list[dict]) -> str:
    """调用 LLM 生成带引用的答案"""
    if not chunks:
        return "未找到相关文档，无法回答该问题。"

    prompt = build_prompt(query, chunks)

    try:
        from openai import OpenAI

        client = OpenAI(
            api_key=settings.llm_api_key,
            base_url=settings.llm_base_url,
        )

        response = client.chat.completions.create(
            model=settings.llm_model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=800,
        )

        return response.choices[0].message.content or ""

    except Exception as e:
        # LLM 不可用时回退到摘要模式
        return _fallback_summary(query, chunks, str(e))


def _fallback_summary(query: str, chunks: list[dict], error: str) -> str:
    """LLM 不可用时的 fallback"""
    lines = [f"[注意：LLM 调用失败 ({error})，以下为检索结果摘要]\n"]
    lines.append(f"查询：{query}\n")
    lines.append("相关片段：\n")
    for i, c in enumerate(chunks):
        lines.append(f"[{i + 1}] {c['title']} ({c['source_name']}, {c['published_at'][:10]})")
        lines.append(f"    {c['body'][:300]}...\n")
    return "\n".join(lines)
