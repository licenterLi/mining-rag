"""自然语言问句 → 过滤条件(时间窗/国家/品类)"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone


# 过滤关键词库
TIME_PATTERNS = [
    (r"近\s*(\d+)\s*天", lambda m: timedelta(days=int(m.group(1)))),
    (r"过[去往]\s*(\d+)\s*天", lambda m: timedelta(days=int(m.group(1)))),
    (r"last\s+(\d+)\s+days?", lambda m: timedelta(days=int(m.group(1)))),
    (r"past\s+(\d+)\s+days?", lambda m: timedelta(days=int(m.group(1)))),
    (r"(?:近|最近)\s*(\d+)\s*周", lambda m: timedelta(weeks=int(m.group(1)))),
    (r"last\s+(\d+)\s+weeks?", lambda m: timedelta(weeks=int(m.group(1)))),
    (r"(\d+)\s*月[以之]?内", lambda m: timedelta(days=int(m.group(1)) * 30)),
    (r"今年", lambda m: _days_since_start_of_year()),
    (r"this year", lambda m: _days_since_start_of_year()),
]

COUNTRY_MAP = {
    "澳洲": "AU", "澳大利亚": "AU", "australia": "AU",
    "中国": "CN", "国内": "CN", "china": "CN", "chinese": "CN",
    "美国": "US", "美国": "US", "united states": "US", "america": "US",
    "智利": "CL", "chile": "CL",
    "印尼": "ID", "印度尼西亚": "ID", "indonesia": "ID",
    "刚果": "CD", "刚果金": "CD", "congo": "CD", "drc": "CD",
    "欧盟": "EU", "欧洲": "EU", "european union": "EU", "europe": "EU",
    "加拿大": "CA", "canada": "CA",
    "秘鲁": "PE", "peru": "PE",
    "巴西": "BR", "brazil": "BR",
    "俄罗斯": "RU", "俄国": "RU", "russia": "RU",
}

COMMODITY_MAP = {
    "锂": "lithium", "碳酸锂": "lithium", "氢氧化锂": "lithium", "lithium": "lithium",
    "铜": "copper", "copper": "copper",
    "镍": "nickel", "nickel": "nickel",
    "锌": "zinc", "zinc": "zinc",
    "钴": "cobalt", "cobalt": "cobalt",
    "铁矿": "iron_ore", "铁矿石": "iron_ore", "iron ore": "iron_ore",
    "稀土": "rare_earth", "rare earth": "rare_earth", "ree": "rare_earth",
    "石墨": "graphite", "graphite": "graphite",
}

SOURCE_TYPE_MAP = {
    "新闻": "news", "news": "news", "报道": "news",
    "政策": "policy", "policy": "policy", "法规": "policy", "规定": "policy", "regulation": "policy",
    "价格": "price", "price": "price", "报价": "price", "行情": "price",
}


def _days_since_start_of_year() -> timedelta:
    now = datetime.now(timezone.utc)
    start = datetime(now.year, 1, 1, tzinfo=timezone.utc)
    return now - start


def parse_filters(query: str) -> dict:
    """从自然语言问句抽取过滤条件，宁缺毋滥"""
    filters: dict = {}
    q_lower = query.lower()

    # 1. 时间窗
    for pattern, fn in TIME_PATTERNS:
        m = re.search(pattern, q_lower)
        if m:
            delta = fn(m) if callable(fn) else fn
            since = datetime.now(timezone.utc) - delta
            filters["time_since"] = since.isoformat()
            break

    # 2. 国家
    for keyword, code in COUNTRY_MAP.items():
        if keyword.lower() in q_lower:
            filters["country"] = code
            break

    # 3. 品类
    filters["commodity"] = []
    for keyword, code in COMMODITY_MAP.items():
        if keyword.lower() in q_lower and code not in filters["commodity"]:
            filters["commodity"].append(code)
    if not filters["commodity"]:
        del filters["commodity"]

    # 4. 来源类型
    for keyword, code in SOURCE_TYPE_MAP.items():
        if keyword.lower() in q_lower:
            filters["source_type"] = code
            break

    return filters
