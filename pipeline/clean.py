"""正文清洗、去噪、时间归一、语言检测、国家/品类标注"""

from __future__ import annotations

import re
from datetime import datetime, timezone

from langdetect import DetectorFactory, detect
from langdetect.lang_detect_exception import LangDetectException

from pipeline.sources.base import RawDoc
from serve.schemas import Document


DetectorFactory.seed = 0

# 国家关键词映射
COUNTRY_KEYWORDS: dict[str, list[str]] = {
    "AU": ["australia", "australian", "澳洲", "澳大利亚", "pilbara", "kalgoorlie", "queensland", "western australia", "DISR"],
    "CN": ["china", "chinese", "中国", "工信部", "发改委", "自然资源部", "稀土集团", "稀土", "江西", "内蒙古", "四川", "国务院"],
    "US": ["united states", "america", "美国", "DOE", "white house", "inflation reduction act", "bipartisan"],
    "CL": ["chile", "chilean", "智利", "codelco", "atacama", "antofagasta"],
    "ID": ["indonesia", "indonesian", "印尼", "印度尼西亚", "苏拉威西", "sulawesi", "摩鹿加", "HPAL"],
    "CD": ["drc", "congo", "刚果", "katanga", "kamoto", "tenke", "lualaba"],
    "EU": ["european union", "european commission", "eu", "欧盟", "CRMA", "critical raw materials act"],
    "CA": ["canada", "canadian", "加拿大", "ontario", "quebec", "british columbia"],
    "PE": ["peru", "peruvian", "秘鲁", "arequipa", "cerro verde"],
    "BR": ["brazil", "brazilian", "巴西", "vale", "carajas", "para"],
    "RU": ["russia", "russian", "俄罗斯", "nornickel", "norilsk"],
    "AR": ["argentina", "argentine", "阿根廷", "salta", "catamarca", "jujuy"],
    "ZM": ["zambia", "zambian", "赞比亚", "copperbelt"],
}

# 品类关键词映射
COMMODITY_KEYWORDS: dict[str, list[str]] = {
    "lithium": ["lithium", "lithium carbonate", "lithium hydroxide", "锂", "碳酸锂", "氢氧化锂", "锂辉石", "spodumene", "LCE", "brine"],
    "copper": ["copper", "铜", "cu", "copper concentrate", "铜精矿", "cathode", "阴极铜"],
    "nickel": ["nickel", "镍", "ni", "nickel pig iron", "镍铁", "NPI", "matte", "高冰镍"],
    "zinc": ["zinc", "锌", "zn", "zinc concentrate", "锌精矿"],
    "cobalt": ["cobalt", "钴", "co", "cobalt sulfate", "硫酸钴", "cobalt hydroxide"],
    "iron_ore": ["iron ore", "铁矿石", "铁矿", "62%", "65%", "fe", "fines", "lump", "pellet"],
    "rare_earth": ["rare earth", "稀土", "ree", "praseodymium", "neodymium", "镨钕", "dysprosium", "terbium", "镝", "铽"],
    "graphite": ["graphite", "石墨", "spherical graphite", "球化石墨"],
}


def clean_raw(raw: RawDoc) -> Document | None:
    """清洗单条 RawDoc → Document"""
    body = _clean_body(raw.body_raw)
    if not body or len(body) < 20:
        return None

    lang = _detect_lang(body, raw.lang)
    country = raw.country or _tag_country(body, raw.title)
    commodity = raw.commodity if raw.commodity else _tag_commodity(body, raw.title)
    published_at = _normalize_datetime(raw.published_at)

    import hashlib

    return Document(
        doc_id=hashlib.sha256(f"{raw.source_type}:{raw.url}:{raw.published_at.isoformat()}".encode()).hexdigest()[:24],
        source_type=raw.source_type,
        source_name=raw.source_name,
        title=raw.title.strip(),
        url=raw.url,
        published_at=published_at,
        fetched_at=raw.fetched_at,
        lang=lang,
        country=country,
        commodity=commodity,
        body=body,
        content_hash=hashlib.md5(body.encode()).hexdigest(),
        raw_payload=raw.raw_meta,
    )


def _clean_body(raw: str) -> str:
    """去 HTML 标签、多余空白、控制字符"""
    text = re.sub(r'<[^>]+>', ' ', raw)
    text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', '', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()


def _detect_lang(text: str, hint: str = "") -> str:
    """语言检测，带 hint 回退"""
    if hint in ("zh", "en"):
        return hint
    try:
        return detect(text[:300])
    except LangDetectException:
        return "en"


def _normalize_datetime(dt: datetime) -> datetime:
    """统一为 UTC datetime"""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _tag_country(body: str, title: str) -> str | None:
    """从正文+标题正则匹配国家标签"""
    combined = (title + " " + body).lower()
    for code, keywords in COUNTRY_KEYWORDS.items():
        for kw in keywords:
            if kw.lower() in combined:
                return code
    return None


def _tag_commodity(body: str, title: str) -> list[str]:
    """从正文+标题匹配品类标签"""
    combined = (title + " " + body).lower()
    matches = []
    for commodity, keywords in COMMODITY_KEYWORDS.items():
        for kw in keywords:
            if kw.lower() in combined:
                matches.append(commodity)
                break
    return matches if matches else ["other"]
