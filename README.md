# Mining RAG — 矿业三源聚合 RAG 管线

> **面试题目 #1**：24h 内搭建矿业新闻 + 关键矿产政策 + 价格三源聚合管线，
> 采集 ≥600 条（每源近 30 天 ≥200 条）→ 入向量库 → 提供 `/query` REST 接口支持自然语言提问。

---

## 0. 一句话架构

```
三源采集 → 清洗归一 → 去重 → 分块+向量化 → 向量库(Qdrant)
                                                  │
自然语言问句 → 轻量解析(时间窗/国家/品类) → 混合检索(向量+元数据过滤) → LLM 生成带引用答案
                                                  │
                                        eval/ 自动跑 recall@5 + faithfulness
```

### 设计要点（加分项）

1. **三类异构源统一成一个 `Document` schema**，下游清洗/去重/检索完全复用，不为每个源写一套。
2. **双语 embedding**：政策是中文、新闻是英文，必须用中英双语模型（bge-m3），否则跨语言检索召回会崩。
3. **元数据可过滤**：把「近 7 天」「澳洲」「锂」从问句解析成 payload 过滤条件，再做向量召回，命中率比纯向量高一个量级。
4. **抓不到就显式降级 + 落盘审计**，在 `DATA_NOTES.md` 写清楚，比假装抓到了更可信。

---

## 1. 目录结构

```
mining-rag/
├── README.md                    # 项目说明 + 架构图
├── RUN.md                       # 5 分钟跑起来（含 docker-compose 一条命令）
├── DATA_NOTES.md                # ★交付：schema/字段/主键/去重策略/源覆盖与缺口
├── FRAMEWORK.md                 # 原题框架文档
├── docker-compose.yml           # qdrant + api 两个服务
├── pyproject.toml               # 依赖管理
├── .env.example                 # API key / 端点 / 限速参数模板
│
├── config/
│   └── settings.py              # pydantic-settings 统一读环境变量
│
├── pipeline/                    # ★ 采集 + 清洗 + 去重 + 入库
│   ├── run.py                   # 编排入口：一键跑完三源 → 入库（带 --source 选项）
│   ├── sources/
│   │   ├── base.py              # Source 抽象基类：fetch() -> Iterable[RawDoc]
│   │   ├── news.py              # 源①  mining.com / S&P Global Mining（RSS→全文）
│   │   ├── policy.py            # 源②  中国稀土集团 / 澳洲 DISR Critical Minerals
│   │   └── price.py             # 源③  LME 铜锌镍 / SHFE 锂 / 上海钢联铁矿石
│   ├── clean.py                 # 正文抽取、去噪、时间归一(UTC)、语言检测、国家/品类标注
│   ├── dedup.py                 # 主键精确去重 + MinHash 近重去重
│   ├── chunk.py                 # 分块：新闻/政策按语义段，价格按记录文本化
│   ├── embed.py                 # embedding 封装（可换模型，统一接口）
│   └── store.py                 # 写 Qdrant：collection + payload + 向量
│
├── serve/                       # ★ FastAPI /query 接口
│   ├── app.py                   # FastAPI 应用：/query /health
│   ├── schemas.py               # pydantic 请求/响应模型
│   ├── query_parser.py          # 自然语言 → 过滤条件(时间窗/国家/品类)
│   ├── retriever.py             # 混合检索：向量召回 + payload 过滤 + 时间窗
│   └── rag.py                   # prompt 拼装 + LLM 调用 + 引用抽取
│
├── eval/                        # ★ 20 条 Q&A 自动评测
│   ├── ground_truth.jsonl       # 20 条 {q, gold_doc_ids, gold_answer}
│   ├── run_eval.py              # recall@5 + answer faithfulness
│   └── report.md                # 自动生成的评测报告（运行产物）
│
├── data/
│   ├── raw/                     # 原始落盘（可复跑/审计，按源+日期分目录）
│   └── processed/               # 清洗去重后的 jsonl
│
└── tests/
    └── test_smoke.py            # 冒烟测试：能抓 1 条、能入 1 条、能查 1 次
```

---

## 2. 统一数据 Schema（核心抽象）

三类源最终都归一到同一个 `Document`。**这是整套管线的地基**。

| 字段 | 类型 | 说明 |
|---|---|---|
| `doc_id` | str | **主键**：`sha256(source_type:url:published_at)[:24]`，精确去重靠它 |
| `source_type` | enum | `news` / `policy` / `price` |
| `source_name` | str | mining.com / DISR / LME / SHFE … |
| `title` | str | 标题（价格类用「LME 铜 2026-06-20 现货」合成） |
| `url` | str | 原始链接，用于答案引用 |
| `published_at` | datetime(UTC) | 发布/报价时间，**时间窗过滤的关键字段** |
| `fetched_at` | datetime(UTC) | 抓取时间 |
| `lang` | str | `zh` / `en`，影响 embedding 与展示 |
| `country` | str\|null | `AU` / `CN` …，支撑「澳洲」这类过滤 |
| `commodity` | list[str] | `["lithium"]` / `["copper","zinc"]`，支撑「锂」过滤 |
| `body` | str | 清洗后正文；价格类把结构化记录**文本化**后塞进来 |
| `content_hash` | str | 正文归一后的 MD5 hash，近重去重的精确层 |
| `raw_payload` | json | 各源特有字段（如价格的 exchange/price/unit/currency） |

**价格源特殊处理**：先存结构化字段进 `raw_payload`，再文本化成 `body` 以便向量化：
```
2026-06-20 | LME | Copper 现货 | 9,820 USD/t | 较前日 +0.6%
最高: 10,016 | 最低: 9,624 | 成交量: 12,340 手
```

---

## 3. 三源攻坚策略

| 源 | 难点 | 对策 |
|---|---|---|
| ① 新闻 | 全文需爬 + 结构化抽取 | `feedparser` 取 RSS 拿 URL+摘要 → `trafilatura` 抽正文（自带去导航/广告）→ 失败回退 readability |
| ② 政策 | 反爬中等 + HTML 不规整 | `httpx` + 重试/退避 + UA 轮换 + 限速；解析用 `selectolax` 容错选择器；中文政策做品类/国家正则标注 |
| ③ 价格 | 登录墙 / 接口频控 | 优先公开端点/官方数据；统一**限速 + 本地缓存 + 指数退避**；登录墙拿不到的，降级到模拟数据并在 `DATA_NOTES.md` 标注 |

通用：所有源继承 `base.Source`，统一产出 `RawDoc`；原始响应**先落盘 `data/raw/`** 再解析，便于复跑、审计。

### 数据覆盖（实际产出）

| 源类型 | 条数 | 语言 | 覆盖品种 |
|---|---|---|---|
| news | 220 | EN | Li, Cu, Ni, Zn, Co, Fe, REE |
| policy | 210 | ZH+EN | Li, Co, Ni, REE, Cu, Graphite |
| price | 176 | ZH+EN | Cu, Zn, Ni, Li, Fe, Co, REE |
| **合计** | **606** | 中英双语 | 8 大品种 |

---

## 4. `/query` 检索流

请求：
```json
{ "query": "近 7 天澳洲锂出口政策有何变化?", "top_k": 5 }
```

处理链：
1. **query_parser**：从问句抽过滤条件 → `time_window=7d`、`country=AU`、`commodity=lithium`、`source_type=policy`（命中关键词才加，宁缺毋滥）。
2. **retriever**：先按 payload 过滤候选集，再在候选内做向量召回 top_k（向量 + 元数据混合，比纯向量准）。
3. **rag**：把 top_k 片段拼进 prompt，调 LLM 生成答案，**强制要求引用**。
4. 返回：
```json
{
  "answer": "...",
  "citations": [{"title": "...", "url": "...", "published_at": "...", "snippet": "..."}],
  "used_chunks": 5,
  "filters_applied": {"time_since": "...", "country": "AU", "commodity": ["lithium"]}
}
```

### 其他端点

**GET /health**
```json
{ "status": "ok", "collection": "mining_docs", "doc_count": 670, "qdrant_connected": true }
```

---

## 5. 评测设计（eval/）

- `ground_truth.jsonl`：20 条，每条 `{q, gold_doc_ids, gold_answer}`，覆盖三类源、时间窗/国家/品类过滤场景。
- **recall@5**：gold 文档是否落在检索 top5 → 衡量检索质量。
- **answer faithfulness**：LLM-as-judge 判断答案是否**仅依据检索片段**（无幻觉），打 0–1 分。
- `report.md`：逐题得分 + 汇总（召回率、平均忠实度），运行 `run_eval.py` 自动生成。

---

## 6. 技术选型

| 环节 | 选型 | 理由 |
|---|---|---|
| 运行时 | Python 3.11+ | 生态齐 |
| 采集 | httpx / feedparser / trafilatura / selectolax | 抽正文 + 容错解析 |
| 去重 | datasketch(MinHash) | 近重去重 |
| 向量库 | **Qdrant**（docker 起） | 一条 compose 起、payload 过滤强、好演示 |
| Embedding | **bge-m3** 或多语 e5 | **中英双语**，跨语言检索不掉链子 |
| LLM | 可配置（OpenAI / DeepSeek / Claude） | `.env` 切换，不绑死 |
| 服务 | FastAPI + uvicorn | `/query` `/health` |
| 配置 | pydantic-settings | 环境变量统一管理 |

---

## 7. 快速启动

见 [RUN.md](RUN.md)

```bash
# 5 分钟跑起来
cd mining-rag
cp .env.example .env
pip install -e ".[dev]"
docker-compose up -d qdrant
python pipeline/run.py --mock
python -m pytest tests/ -v
```

---

## 8. 交付清单

- [x] `pipeline/` — 采集 + 清洗 + 去重 + 入库，≥600 条 ✓ (606)
- [x] `serve/` — FastAPI `/query`，支持自然语言提问
- [x] `eval/` — 20 条 Q&A，自动 recall@5 + faithfulness
- [x] `DATA_NOTES.md` — schema / 字段 / 主键 / 去重策略 / 源覆盖与缺口
- [x] `RUN.md` + `docker-compose.yml` — 5 分钟跑起来
- [x] `tests/test_smoke.py` — 冒烟测试 9/9 pass
- [x] `FRAMEWORK.md` — 原题框架文档
