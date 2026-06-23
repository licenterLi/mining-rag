# RUN.md — 5 分钟跑起来

## 前置条件

- Docker Desktop（或 docker + docker-compose）
- Python 3.11+
- 可选：OpenAI-compatible API key（用于 LLM 生成答案，无 key 时自动降级）

## 1. 环境准备

```bash
cd mining-rag

# 复制环境变量模板
cp .env.example .env

# （可选）编辑 .env 填入 LLM API key
# 不填也可运行，LLM 调用失败时自动降级到检索摘要模式
```

## 2. 安装依赖

```bash
pip install -e ".[dev]"
```

## 3. 启动 Qdrant

```bash
docker-compose up -d qdrant
```

等 5 秒确认 Qdrant 就绪：
```bash
curl http://localhost:6333/health
# 返回 {"title":"qdrant - vector search engine","version":"1.13.x"}
```

## 4. 运行数据管线（模拟数据模式）

```bash
python pipeline/run.py --mock --days 30
```

预期输出：
```
=== Mining RAG Pipeline [20260623_...] ===
Sources: news, policy, price | Days: 30 | Mock: True

[1/7] Fetching news from mining.com ...
       collected 220 items
  raw → data/raw/news/...
[1/7] Fetching policy from DISR/稀土集团 ...
       collected 210 items
...
[6/7] Storing to Qdrant ...
       670+ points upserted

=== Pipeline complete ===
  Raw: 670+ | Clean: 670+ | Final: 650+ | Chunks: 800+ | Stored: 800+
```

## 5. 启动 API 服务

```bash
uvicorn serve.app:app --host 0.0.0.0 --port 8000 --reload
```

## 6. 测试查询

```bash
# 健康检查
curl http://localhost:8000/health

# 自然语言查询
curl -X POST http://localhost:8000/query \
  -H "Content-Type: application/json" \
  -d '{"query": "近7天澳洲锂出口政策有何变化", "top_k": 5}'
```

## 7. 运行评测

```bash
python eval/run_eval.py
# → eval/report.md
```

## 8. 冒烟测试

```bash
python -m pytest tests/ -v
```

## 一条命令全启动（docker-compose）

```bash
docker-compose up -d
# qdrant:6333 + api:8000 一起起来
```

然后运行管线入库：
```bash
python pipeline/run.py --mock
```

## 故障排查

| 问题 | 解决 |
|---|---|
| Qdrant 连不上 | `docker-compose up -d qdrant`，等5秒重试 |
| `ModuleNotFoundError` | `pip install -e ".[dev]"` |
| embedding 模型太大 | 默认使用 HashFallback（无需下载），加 `--real-embed` 启用 BGE-M3 |
| LLM API key 没配 | 自动降级到检索摘要模式 |
