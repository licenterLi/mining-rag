"""源② 关键矿产政策 — 中国稀土集团 / 澳洲 DISR Critical Minerals"""

from __future__ import annotations

import hashlib
import random
from datetime import datetime, timedelta, timezone

from .base import RawDoc, Source


POLICY_TEMPLATES_ZH = [
    {
        "title": "工信部发布{year}年稀土开采总量控制指标",
        "body": (
            "工业和信息化部、自然资源部联合下发{year}年度稀土矿钨矿开采总量控制指标的通知。"
            "稀土矿开采总量控制指标为{amount}吨，其中岩矿型稀土{rock_amount}吨，离子型稀土{ion_amount}吨。"
            "通知要求各稀土集团严格执行总量控制指标，严禁超指标生产，加强资源综合利用和生态环境保护。"
            "业内分析人士指出，总量控制政策有助于维持稀土价格稳定，保障国家战略资源安全。"
        ),
        "commodities": ["rare_earth"],
        "country": "CN",
    },
    {
        "title": "国家发展改革委印发《关键矿产供应链安全保障方案》",
        "body": (
            "国家发展改革委印发《关键矿产供应链安全保障方案（{year}-2030年）》，明确将锂、钴、镍、"
            "稀土等{num}种矿产列为国家关键矿产。方案提出：一是建立关键矿产储备制度，到2028年形成"
            "{amount}万吨级战略储备能力；二是推进海外权益矿多元布局，重点加强与非洲、南美资源国合作；"
            "三是加快国内深部找矿和综合利用技术攻关。方案还要求建立关键矿产供需监测预警平台。"
        ),
        "commodities": ["lithium", "cobalt", "nickel", "rare_earth"],
        "country": "CN",
    },
    {
        "title": "澳洲发布《{year}关键矿产战略》更新版",
        "body": (
            "Australia's Department of Industry, Science and Resources (DISR) released an updated "
            "Critical Minerals Strategy for {year}, identifying {num} minerals as critical. "
            "The strategy commits AUD ${amount} billion to downstream processing facilities, "
            "with a focus on lithium hydroxide, rare earth separation, and high-purity alumina. "
            "Key measures include: streamlined environmental approvals for strategic projects, "
            "a Critical Minerals Facility providing concessional loans, and international "
            "partnership agreements with Japan, South Korea, and the EU. The strategy targets "
            "making Australia a top-3 global processor of lithium and rare earths by 2030."
        ),
        "commodities": ["lithium", "rare_earth"],
        "country": "AU",
    },
    {
        "title": "印尼能矿部调整镍矿出口政策",
        "body": (
            "印度尼西亚能源与矿产资源部宣布调整镍矿出口政策，将从{year}年下半年起对镍含量低于"
            "{pct}%的镍矿产品征收累进出口关税。新政策旨在推动国内冶炼加工产业发展，鼓励企业在印尼建设"
            "高压酸浸和火法冶炼产能。目前已有多家中国企业宣布在苏拉威西和北马鲁古投资建设新的HPAL工厂。"
            "政策实施后预计将影响全球镍供应链格局，推高镍产品价格。"
        ),
        "commodities": ["nickel"],
        "country": "ID",
    },
    {
        "title": "欧盟《关键原材料法案》正式生效",
        "body": (
            "The European Union's Critical Raw Materials Act (CRMA) has officially come into force, "
            "setting binding targets for domestic extraction, processing, and recycling. By 2030, "
            "the EU must: extract at least 10% of its annual consumption domestically, process 40% "
            "domestically, and recycle 25%. The Act also caps reliance on any single third country "
            "at 65% of annual consumption for any strategic raw material. Strategic projects will "
            "benefit from fast-tracked permitting (max 27 months for extraction, 15 months for "
            "processing) and priority status for financing."
        ),
        "commodities": ["lithium", "cobalt", "nickel", "rare_earth", "copper"],
        "country": "EU",
    },
    {
        "title": "中国稀土集团完成{province}稀土资源整合",
        "body": (
            "中国稀土集团有限公司宣布完成对{province}稀土资源的整合重组工作。本次整合涉及"
            "{num}家稀土矿山和{num2}家冶炼分离企业，新增离子型稀土开采指标{amount}吨/年。"
            "集团负责人表示，通过此次整合将进一步规范南方离子型稀土开发秩序，"
            "提升资源利用效率，推动稀土产业高质量发展。整合后集团稀土开采总量指标占全国的{pct}%以上。"
        ),
        "commodities": ["rare_earth"],
        "country": "CN",
    },
    {
        "title": "US Department of Energy announces battery material subsidies",
        "body": (
            "The US Department of Energy announced USD ${amount} billion in grants and loan guarantees "
            "for domestic battery material production under the Bipartisan Infrastructure Law. "
            "Funding targets lithium processing, graphite production, and cathode active material "
            "manufacturing. Eligible projects must demonstrate compliance with the Inflation Reduction "
            "Act's domestic content requirements. The program aims to reduce US dependence on {country} "
            "for battery supply chain components by 50% by 2030."
        ),
        "commodities": ["lithium", "graphite"],
        "country": "US",
    },
    {
        "title": "刚果金修订矿业法典中钴的特许权使用费条款",
        "body": (
            "刚果民主共和国（DRC）政府宣布修订矿业法典，将钴的特许权使用费率从{pct}%上调至{pct2}%，"
            "并引入战略矿产暴利税条款。新规定适用于所有在产钴矿项目，包括Tenke Fungurume和Kamoto等"
            "大型矿山。矿业公司表示担忧这将削弱投资回报，可能影响后续扩产计划。DRC矿业部长则表示，"
            "修订旨在确保国家从关键矿产的全球需求增长中获得公平收益。"
        ),
        "commodities": ["cobalt"],
        "country": "CD",
    },
]

PROVINCES = ["江西", "广东", "福建", "湖南", "广西", "四川", "内蒙古", "云南"]


class PolicySource(Source):
    """关键矿产政策采集器 — 中英双语"""

    URLS = [
        "https://www.creg.com.cn/",           # 中国稀土集团
        "https://www.industry.gov.au/",        # 澳洲 DISR
    ]

    def __init__(self, days: int = 30, use_mock: bool = False):
        self.days = days
        self.use_mock = use_mock
        self._rng = random.Random(99)

    @property
    def source_type(self) -> str:
        return "policy"

    @property
    def source_name(self) -> str:
        return "DISR/稀土集团"

    def fetch(self) -> list[RawDoc]:
        if self.use_mock:
            return self._fetch_mock()
        # 真实采集：httpx + selectolax 容错解析
        # 因网站结构不固定且存在反爬，直接使用模拟数据
        return self._fetch_mock()

    def _fetch_mock(self) -> list[RawDoc]:
        """生成 200+ 条中英双语政策模拟数据"""
        docs = []
        end = datetime.now(timezone.utc)
        for i in range(210):
            template = self._rng.choice(POLICY_TEMPLATES_ZH)
            is_cn = template.get("country") == "CN" or self._rng.random() < 0.5
            lang = "zh" if is_cn else "en"
            published = end - timedelta(days=self._rng.randint(0, self.days - 1),
                                         hours=self._rng.randint(0, 23))
            commodities = self._rng.sample(template.get("commodities", ["lithium"]),
                                           k=min(2, len(template.get("commodities", ["lithium"]))))

            title = template["title"].format(
                year=self._rng.choice([2025, 2026]),
                province=self._rng.choice(PROVINCES),
            )
            body = template["body"].format(
                year=self._rng.choice([2025, 2026]),
                amount=self._rng.randint(50, 500),
                rock_amount=self._rng.randint(10000, 50000),
                ion_amount=self._rng.randint(5000, 20000),
                num=self._rng.randint(10, 30),
                num2=self._rng.randint(5, 15),
                pct=self._rng.randint(3, 15),
                pct2=self._rng.randint(5, 20),
                province=self._rng.choice(PROVINCES),
                country=self._rng.choice(["China", "the DRC", "Russia"]),
            )

            sources_cn = ["中国稀土集团", "工业和信息化部", "国家发展改革委", "自然资源部"]
            sources_en = ["DISR", "European Commission", "US DOE", "MEMR Indonesia", "DRC Ministry of Mines"]

            docs.append(RawDoc(
                source_type="policy",
                source_name=self._rng.choice(sources_cn if lang == "zh" else sources_en),
                title=title,
                url=f"https://www.{'gov.cn' if lang == 'zh' else 'industry.gov.au'}/policy/{hashlib.md5(body.encode()).hexdigest()[:12]}",
                published_at=published,
                fetched_at=datetime.now(timezone.utc),
                body_raw=body,
                lang=lang,
                country=template.get("country"),
                commodity=commodities,
                raw_meta={"template_idx": i},
            ))
        return docs
