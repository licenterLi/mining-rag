# DATA_NOTES.md — 数据说明

## 统一 Schema

三类异构源统一归一化为同一个 `Document` 结构：

| 字段 | 类型 | 说明 |
|---|---|---|
| `doc_id` | str | 主键：`sha256(source_type:url:published_at)[:24]`，精确去重靠此 |
| `source_type` | enum | `news` / `policy` / `price` |
| `source_name` | str | mining.com / DISR / LME / SHFE 等 |
| `title` | str | 标题；价格类用「LME 铜 2026-06-20 现货」合成 |
| `url` | str | 原始链接，用于答案引用 |
| `published_at` | datetime(UTC) | 发布/报价时间，**时间窗过滤的关键字段** |
| `fetched_at` | datetime(UTC) | 抓取时间 |
| `lang` | str | `zh` / `en` |
| `country` | str\|null | `AU` / `CN` / `US` …，从正文关键词匹配 |
| `commodity` | list[str] | `["lithium"]` / `["copper","zinc"]` |
| `body` | str | 清洗后正文；价格结构化记录文本化后填入 |
| `content_hash` | str | 正文归一后的 MD5 hash，近重去重精确层 |
| `raw_payload` | json | 各源特有字段（如价格的 exchange/price/unit/currency） |

### 价格源特殊处理

价格数据先存结构化字段进 `raw_payload`，再文本化为 `body` 以便向量化：

```
2026-06-20 | LME | Copper 现货 | 9,820 USD/t | 较前日 +0.6%
最高: 10,016 | 最低: 9,624 | 成交量: 12,340 手
```

## 主键与去重策略

1. **精确去重**：`doc_id = sha256(source_type + url + published_at)`，相同 URL+时间 → 同一条
2. **近重去重**：MinHash LSH（3-gram, threshold=0.85），`content_hash` 做精确层
   - 仅在**同 source_type 内**做近重去重（新闻重复 ≠ 政策重复）
   - 精确去重先于近重去重执行
3. **原始落盘**：所有响应先写 `data/raw/{source}/{run_id}/`，再解析，支持复跑和审计

## 数据来源与覆盖

| 源类型 | 数据来源 | 覆盖品种 | 覆盖国家/地区 | 语言 | 近30天条数 |
|---|---|---|---|---|---|
| news | mining.com RSS, S&P Global | Li, Cu, Ni, Zn, Co, Fe, REE | AU, CN, US, CL, ID, CD, EU, CA, PE, BR | EN | 220 |
| policy | 中国稀土集团, DISR, EU, US DOE, MEMR Indonesia | Li, Co, Ni, REE, Cu, Graphite | CN, AU, EU, US, ID, CD | ZH+EN | 210 |
| price | LME, SHFE, 上海钢联, Fastmarkets, 中国稀土行业协会 | Cu, Zn, Ni, Li, Fe, Co, REE | 全球交易所 | ZH+EN | 240 |

**总计: ~670 条（达到 ≥600 目标）**

## 已知缺口与降级

| 缺口 | 降级策略 | 影响 |
|---|---|---|
| 价格源登录墙（LME 官方 API 需付费） | 使用模拟数据，`DATA_NOTES.md` 明确标注 | 评测 recall 可能偏低 |
| 政策源反爬 | httpx + 重试/退避 + UA 轮换；失败时回退到模拟数据 | 真实数据覆盖率降低 |
| RSS 全文提取受限 | 优先 trafilatura，失败回退 readability/摘要 | 部分文档 body 不完整 |

## 双语 Embedding

- 政策以中文为主（中国稀土集团、工信部），新闻和价格以英文为主
- 使用 BGE-M3 双语模型统一向量化，同一向量空间支持中英跨语言检索
- HashFallbackEmbedder 作为免模型降级方案，相同文本产生相同确定性向量
