"""SEO & live Thai horror trend researcher (runs before story drafting)."""
from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET
from typing import Any

import requests

logger = logging.getLogger(__name__)

GOOGLE_NEWS_GHOST_RSS = (
    "https://news.google.com/rss/search?"
    "q=%E0%B8%AB%E0%B8%99%E0%B8%B1%E0%B8%87%E0%B8%9C%E0%B8%B5%E0%B9%84%E0%B8%97%E0%B8%A2"
    "+OR+%E0%B8%95%E0%B8%B3%E0%B8%99%E0%B8%B2%E0%B8%99%E0%B8%9C%E0%B8%B5"
    "+OR+The+Ghost+Radio"
    "+OR+%E0%B8%9C%E0%B9%88%E0%B8%B2%E0%B8%88%E0%B9%89%E0%B8%B2%E0%B8%99"
    "&hl=th&gl=TH&ceid=TH:th"
)

# Evergreen + active Thai folklore SEO seeds sorted by high search curiosity ("... คืออะไร / ตำนาน")
ACTIVE_SEO_WATCHLIST: list[dict[str, str]] = [
    {
        "topic": "พิธีผ่าจ้าน คืออะไร ตำนานตัดขาดคนเป็นกับคนตาย ล้านนา",
        "matched_keyword": "ผ่าจ้าน",
        "source": "seo_watchlist_2569",
    },
    {
        "topic": "ตำนานเสือสมิงเขาขวาง คืออะไร เรื่องเล่าพรานป่าและอาถรรพ์",
        "matched_keyword": "เสือสมิง",
        "source": "seo_watchlist_2569",
    },
    {
        "topic": "คำสารภาพของหมอผี โหงพราย และคาถาอาคมโบราณ คืออะไร",
        "matched_keyword": "หมอผี",
        "source": "seo_watchlist_2569",
    },
    {
        "topic": "ผีกระสือ คืออะไร เปิดตำนานความเชื่อและวิธีป้องกันของคนโบราณ",
        "matched_keyword": "กระสือ",
        "source": "seo_evergreen",
    },
    {
        "topic": "ผีปอบ คืออะไร ที่มาความเชื่อเรื่องผิดครูและว่านสมุนไพร",
        "matched_keyword": "ปอบ",
        "source": "seo_evergreen",
    },
    {
        "topic": "ทำไมโบราณห้ามเคาะจานข้าว ความเชื่อเรื่องเปรตที่สืบต่อกันมา",
        "matched_keyword": "เคาะจาน",
        "source": "seo_evergreen",
    },
]

_TREND_KEYWORDS = (
    "ผ่าจ้าน",
    "เสือสมิง",
    "ธี่หยด",
    "หมอผี",
    "กิ่งแก้ว",
    "สัปเหร่อ",
    "กระสือ",
    "ปอบ",
    "นางตานี",
    "เปรต",
    "กองกอย",
    "ยายวรนาฏ",
    "ความเชื่อ",
    "ตำนาน",
)


def _clean_rss_title(raw: str) -> str:
    text = re.sub(r"\s*-\s*[^-]+$", "", raw or "").strip()
    return re.sub(r"\s+", " ", text)


def fetch_trending_ghost_topics(limit: int = 8, timeout: int = 10) -> list[dict[str, str]]:
    """Queries Google News Thailand RSS for active Thai horror movie & ghost lore search trends."""
    discovered: list[dict[str, str]] = []
    seen_topics: set[str] = set()

    try:
        resp = requests.get(
            GOOGLE_NEWS_GHOST_RSS,
            headers={"User-Agent": "Mozilla/5.0 (compatible; ThaiGhostSEO/1.0)"},
            timeout=timeout,
        )
        if resp.ok and resp.text.strip():
            root = ET.fromstring(resp.text)
            for item in root.findall("./channel/item"):
                raw_title = (item.findtext("title") or "").strip()
                clean = _clean_rss_title(raw_title)
                if not clean or clean in seen_topics:
                    continue
                matched = next((kw for kw in _TREND_KEYWORDS if kw in clean), "เรื่องผี")
                seen_topics.add(clean)
                discovered.append(
                    {
                        "topic": clean,
                        "matched_keyword": matched,
                        "source": "google_news_th",
                    }
                )
                if len(discovered) >= limit:
                    break
    except Exception as exc:
        logger.info("Live Ghost SEO RSS unavailable (%s); falling back to curated SEO watchlist.", exc)

    for seed in ACTIVE_SEO_WATCHLIST:
        if len(discovered) >= limit:
            break
        if seed["topic"] not in seen_topics:
            seen_topics.add(seed["topic"])
            discovered.append(dict(seed))

    return discovered[:limit]


def pick_seo_ghost_topic(gemini_key: str = "", day_index: int = 0) -> dict[str, Any]:
    """Selects top SEO-aligned folklore topic, prioritizing active movie/lore curiosity."""
    trends = fetch_trending_ghost_topics(limit=8)
    # Prefer live RSS trend containing a recognizable Thai horror keyword; otherwise rotate SEO watchlist
    for t in trends:
        if t.get("source") == "google_news_th" and t.get("matched_keyword") != "เรื่องผี":
            return t
    if trends:
        return trends[day_index % len(trends)]
    return dict(ACTIVE_SEO_WATCHLIST[0])
