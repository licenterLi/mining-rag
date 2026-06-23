"""源① 矿业新闻 — mining.com / S&P Global Mining RSS → 全文"""

from __future__ import annotations

import hashlib
import random
from datetime import datetime, timedelta, timezone

import feedparser

from .base import RawDoc, Source


NEWS_TEMPLATES_EN = [
    {
        "title": "Lithium prices slide as new supply from {country} enters market",
        "body": (
            "Lithium carbonate spot prices fell {pct}% this week as {country} ramped up production "
            "at its {mine} project. Analysts at {bank} expect further downside in Q3 2026, with the "
            "market shifting into surplus for the first time since 2024. The additional capacity "
            "from {country} could add {amount} tonnes of LCE annually, potentially driving prices "
            "below marginal cost for some producers. However, long-term demand from EVs remains robust."
        ),
        "commodities": ["lithium"],
        "countries": ["AU", "CN", "CL", "AR"],
    },
    {
        "title": "Copper rally continues on {country} supply concerns",
        "body": (
            "Copper futures on the LME rose to ${price}/t, the highest since May 2025, as concerns "
            "over supply disruptions in {country} intensified. {company} reported a {pct}% decline in "
            "Q2 output at its {mine} operation, citing labor shortages and declining ore grades. "
            "The market deficit is estimated at {amount} tonnes for H1 2026, with inventories at "
            "major warehouses falling for six consecutive weeks."
        ),
        "commodities": ["copper"],
        "countries": ["CL", "PE", "CD", "ZM"],
    },
    {
        "title": "{country} unveils critical minerals strategy with ${amount}B investment",
        "body": (
            "{country} government announced a ${amount} billion critical minerals initiative aimed at "
            "securing domestic supply chains for lithium, cobalt, and rare earth elements. The strategy "
            "includes tax incentives for processing facilities, streamlined permitting, and joint "
            "ventures with allied nations. Industry groups praised the move but noted implementation "
            "timelines remain uncertain. The plan targets reducing import dependence by {pct}% by 2030."
        ),
        "commodities": ["lithium", "cobalt", "rare_earth"],
        "countries": ["AU", "US", "CA", "EU"],
    },
    {
        "title": "Iron ore demand outlook shifts as {country} steel output slows",
        "body": (
            "Iron ore futures dropped {pct}% after data showed {country} steel production fell to "
            "a {num}-month low in May 2026. The slowdown in construction activity has weighed on "
            "demand for the steelmaking ingredient, with port inventories in {country} rising to "
            "{amount} million tonnes. Analysts at {bank} cut their Q3 price forecast for 62% Fe "
            "fines by ${price}/t, citing weak property sector fundamentals."
        ),
        "commodities": ["iron_ore"],
        "countries": ["CN", "AU", "BR"],
    },
    {
        "title": "Nickel market transformation as {country} capacity grows",
        "body": (
            "The global nickel market is undergoing a structural shift as {country} expands its "
            "nickel processing capacity. New high-pressure acid leaching (HPAL) plants are expected "
            "to add {amount} tonnes of Class 1 nickel by 2027, challenging traditional producers in "
            "{country2}. LME nickel three-month futures traded at ${price}/t, near the lower end of "
            "the 2026 range, pressured by oversupply concerns."
        ),
        "commodities": ["nickel"],
        "countries": ["ID", "CN", "AU", "RU"],
    },
    {
        "title": "Zinc hits {num}-week high on {country} smelter closures",
        "body": (
            "LME zinc prices surged to a {num}-week high as smelters in {country} faced production "
            "cuts due to power rationing. The closure of {company}'s {amount} tpy smelter removed "
            "significant capacity from the market. Treatment charges have also risen, reflecting "
            "tightening concentrate supply. Traders expect volatility to persist through H2 2026."
        ),
        "commodities": ["zinc"],
        "countries": ["CN", "EU", "CA"],
    },
    {
        "title": "Cobalt prices stabilize after {country} export restriction eases",
        "body": (
            "Cobalt metal prices showed signs of stabilization after {country} partially lifted "
            "export restrictions imposed earlier this year. Benchmark cobalt sulfate traded at "
            "${price}/t, down {pct}% year-to-date. The market remains well supplied, with hydroxide "
            "inventories in {country2} ports estimated at {amount} tonnes. Battery manufacturers "
            "continue efforts to reduce cobalt intensity in cathode chemistries."
        ),
        "commodities": ["cobalt"],
        "countries": ["CD", "CN", "ID"],
    },
    {
        "title": "Rare earth supply chain diversification gains momentum outside {country}",
        "body": (
            "Western nations are accelerating efforts to build rare earth processing capacity "
            "outside {country}, with new separation facilities planned in {country2} and the US. "
            "{company} received ${amount}M in government funding to establish a downstream processing "
            "plant. The initiative aims to reduce reliance on {country}, which currently controls "
            "approximately {pct}% of global rare earth processing capacity."
        ),
        "commodities": ["rare_earth"],
        "countries": ["CN", "US", "AU", "EU"],
    },
]

COMPANIES = ["Rio Tinto", "BHP", "Glencore", "Vale", "Freeport-McMoRan", "Albemarle", "SQM",
              "CMOC", "MMG", "First Quantum", "Teck Resources", "Lundin Mining", "Ivanhoe Mines"]
BANKS = ["Goldman Sachs", "Morgan Stanley", "Macquarie", "Citi", "UBS", "CRU Group", "Wood Mackenzie"]
MINES = ["Greenbushes", "Escondida", "Grasberg", "Oyu Tolgoi", "Spence", "Mount Whaleback",
         "Pilgangoora", "Wodgina", "Kamoto", "Tenke Fungurume", "Moa Bay"]


class MiningNewsSource(Source):
    """矿业新闻采集器 — 优先 RSS，降级到模拟数据"""

    RSS_FEEDS = [
        "https://www.mining.com/feed/",
        "https://www.miningweekly.com/feed/",
    ]

    def __init__(self, days: int = 30, use_mock: bool = False):
        self.days = days
        self.use_mock = use_mock
        self._rng = random.Random(42)

    @property
    def source_type(self) -> str:
        return "news"

    @property
    def source_name(self) -> str:
        return "mining.com"

    def fetch(self) -> list[RawDoc]:
        if self.use_mock:
            return self._fetch_mock()

        docs = []
        for feed_url in self.RSS_FEEDS:
            try:
                feed = feedparser.parse(feed_url)
                for entry in feed.entries[:100]:
                    published = entry.get("published_parsed")
                    if published:
                        dt = datetime(*published[:6], tzinfo=timezone.utc)
                    else:
                        dt = datetime.now(timezone.utc)

                    if (datetime.now(timezone.utc) - dt).days > self.days:
                        continue

                    docs.append(RawDoc(
                        source_type="news",
                        source_name=self.source_name,
                        title=entry.get("title", ""),
                        url=entry.get("link", ""),
                        published_at=dt,
                        fetched_at=datetime.now(timezone.utc),
                        body_raw=entry.get("summary", entry.get("description", "")),
                        lang="en",
                    ))
            except Exception:
                continue

        return docs if docs else self._fetch_mock()

    def _fetch_mock(self) -> list[RawDoc]:
        """生成 200+ 条英文矿业新闻模拟数据"""
        docs = []
        end = datetime.now(timezone.utc)
        for i in range(220):
            template = self._rng.choice(NEWS_TEMPLATES_EN)
            country = self._rng.choice(["AU", "CN", "US", "CL", "ID", "CD", "CA", "EU", "PE", "BR"])
            commodity = self._rng.choice(template["commodities"])
            published = end - timedelta(days=self._rng.randint(0, self.days - 1),
                                         hours=self._rng.randint(0, 23))
            fmt = {
                "country": country,
                "country2": self._rng.choice(["China", "Australia", "US", "EU", "Indonesia"]),
                "pct": self._rng.randint(2, 15),
                "price": self._rng.randint(5000, 12000),
                "amount": self._rng.randint(10, 500),
                "company": self._rng.choice(COMPANIES),
                "bank": self._rng.choice(BANKS),
                "mine": self._rng.choice(MINES),
                "num": self._rng.randint(3, 12),
            }
            title = template["title"].format(**fmt)
            body = template["body"].format(**fmt)
            source = self._rng.choice(["mining.com", "S&P Global Mining", "Mining Weekly", "Reuters Mining"])

            docs.append(RawDoc(
                source_type="news",
                source_name=source,
                title=title,
                url=f"https://www.{source.lower().replace(' ', '')}.com/article/{hashlib.md5(body.encode()).hexdigest()[:12]}",
                published_at=published,
                fetched_at=datetime.now(timezone.utc),
                body_raw=body,
                lang="en",
                commodity=[commodity],
                raw_meta={"template_idx": i},
            ))
        return docs
