# Mining RAG — 矿业三源聚合 RAG 管线

> 24h 内搭建的矿业新闻 + 关键矿产政策 + 价格三源聚合管线。
> 采集 ≥600 条 → 入向量库 → 提供 `/query` REST 接口支持自然语言提问。

## 架构

```
三源采集 → 清洗归一 → 去重 → 分块+向量化 → 向量库(Qdrant)
                                                  │
自然语言问句 → 轻量解析(时间窗/国家/品类) → 混合检索(向量+元数据过滤) → LLM 生成带引用答案
```

### 三类数据源

| 源 | 采集目标 | 语言 | 条数(≥) |
|---|---|---|---|
| ① 新闻 | mining.com / S&P Global Mining RSS | EN | 220 |
| ② 政策 | 中国稀土集团 / 澳洲 DISR / EU CRMA | ZH+EN | 210 |
| ③ 价格 | LME 铜锌镍 / SHFE 碳酸锂 / 上海钢联铁矿石 | ZH+EN | 240 |

### 技术栈

- **运行时**: Python 3.11+
- **向量库**: Qdrant (Docker)
- **Embedding**: BGE-M3 双语 (可降级到 HashFallback 免模型)
- **LLM**: 可配置 (OpenAI / DeepSeek / Claude)
- **服务**: FastAPI + uvicorn
- **配置**: pydantic-settings

## 快速启动

见 [RUN.md](RUN.md)

## 目录结构

```
mining-rag/
├── README.md
├── RUN.md
├── DATA_NOTES.md
├── docker-compose.yml
├── pyproject.toml
├── .env.example
├── config/settings.py
├── pipeline/          # 采集 + 清洗 + 去重 + 入库
├── serve/             # FastAPI /query /health
├── eval/              # 20 条 Q&A 自动评测
├── data/              # 原始/处理后数据
└── tests/             # 冒烟测试
```

## API

### POST /query

```json
{
  "query": "近 7 天澳洲锂出口政策有何变化?",
  "top_k": 5
}
```

响应：
```json
{
  "answer": "...",
  "citations": [{"title": "...", "url": "...", "published_at": "...", "snippet": "..."}],
  "used_chunks": 5
}
```

### GET /health
```json
{
  "status": "ok",
  "collection": "mining_docs",
  "doc_count": 670,
  "qdrant_connected": true
}
```
