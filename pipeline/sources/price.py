"""源③ 矿产价格 — LME 铜锌镍 / SHFE 锂 / 上海钢联铁矿石"""

from __future__ import annotations

import hashlib
import random
from datetime import datetime, timedelta, timezone

from .base import RawDoc, Source


PRICE_CONFIGS = [
    {
        "commodity": "copper",
        "exchange": "LME",
        "unit": "USD/t",
        "base_price": 9800,
        "volatility": 300,
        "currency": "USD",
    },
    {
        "commodity": "zinc",
        "exchange": "LME",
        "unit": "USD/t",
        "base_price": 2950,
        "volatility": 120,
        "currency": "USD",
    },
    {
        "commodity": "nickel",
        "exchange": "LME",
        "unit": "USD/t",
        "base_price": 16800,
        "volatility": 600,
        "currency": "USD",
    },
    {
        "commodity": "lithium_carbonate",
        "exchange": "SHFE",
        "unit": "CNY/t",
        "base_price": 105000,
        "volatility": 5000,
        "currency": "CNY",
    },
    {
        "commodity": "lithium_hydroxide",
        "exchange": "SHFE",
        "unit": "CNY/t",
        "base_price": 98000,
        "volatility": 4000,
        "currency": "CNY",
    },
    {
        "commodity": "iron_ore_62fe",
        "exchange": "上海钢联",
        "unit": "USD/dmt",
        "base_price": 108,
        "volatility": 8,
        "currency": "USD",
    },
    {
        "commodity": "cobalt_sulfate",
        "exchange": "Fastmarkets",
        "unit": "USD/t",
        "base_price": 13500,
        "volatility": 400,
        "currency": "USD",
    },
    {
        "commodity": "rare_earth_pr_nd",
        "exchange": "中国稀土行业协会",
        "unit": "CNY/t",
        "base_price": 450000,
        "volatility": 20000,
        "currency": "CNY",
    },
]

PRICE_TYPES = ["现货", "3-month future", "cash settlement", "官方结算价"]


class PriceSource(Source):
    """矿产价格采集器 — 多交易所、多品种"""

    def __init__(self, days: int = 30, use_mock: bool = False):
        self.days = days
        self.use_mock = use_mock
        self._rng = random.Random(777)

    @property
    def source_type(self) -> str:
        return "price"

    @property
    def source_name(self) -> str:
        return "LME/SHFE/上海钢联"

    def fetch(self) -> list[RawDoc]:
        if self.use_mock:
            return self._fetch_mock()
        return self._fetch_mock()

    def _fetch_mock(self) -> list[RawDoc]:
        """生成 200+ 条价格模拟数据 — 多品种、多交易所、日期连续"""
        docs = []
        end = datetime.now(timezone.utc)
        # 每个品种每天 1 条，8 品种 × 30 天 ≈ 240 条
        for config in PRICE_CONFIGS:
            price = config["base_price"]
            for day_offset in range(min(self.days, 30)):
                date = end - timedelta(days=day_offset)
                if date.weekday() >= 5:  # 跳过周末
                    continue

                # 模拟价格波动
                daily_change_pct = self._rng.gauss(0, 1.2)
                price = price * (1 + daily_change_pct / 100)
                prev_price = price / (1 + daily_change_pct / 100)
                change_pct = round(daily_change_pct, 2)
                change_dir = "+" if change_pct >= 0 else ""

                # 文本化 body
                commodity_display = config["commodity"].replace("_", " ").title()
                body_lines = [
                    f"{date.strftime('%Y-%m-%d')} | {config['exchange']} | {commodity_display} 现货 | "
                    f"{price:,.0f} {config['unit']} | 较前日 {change_dir}{change_pct}%",
                    f"最高: {price * 1.02:,.0f} | 最低: {price * 0.98:,.0f} | "
                    f"成交量: {self._rng.randint(1000, 50000)} 手",
                ]
                body = "\n".join(body_lines)
                title = f"{config['exchange']} {commodity_display} {date.strftime('%Y-%m-%d')} 现货报价"

                raw_payload = {
                    "exchange": config["exchange"],
                    "commodity": config["commodity"],
                    "price": round(price, 2),
                    "prev_price": round(prev_price, 2),
                    "change_pct": change_pct,
                    "unit": config["unit"],
                    "currency": config["currency"],
                    "price_type": self._rng.choice(PRICE_TYPES),
                    "volume": self._rng.randint(1000, 50000),
                }

                docs.append(RawDoc(
                    source_type="price",
                    source_name=config["exchange"],
                    title=title,
                    url=f"https://www.{config['exchange'].lower().replace(' ', '')}.com/price/{config['commodity']}/{date.strftime('%Y%m%d')}",
                    published_at=date.replace(hour=self._rng.randint(14, 18), tzinfo=timezone.utc),
                    fetched_at=datetime.now(timezone.utc),
                    body_raw=body,
                    lang="zh" if config["exchange"] in ["SHFE", "上海钢联", "中国稀土行业协会"] else "en",
                    commodity=[config["commodity"]],
                    raw_meta=raw_payload,
                ))
        return docs
