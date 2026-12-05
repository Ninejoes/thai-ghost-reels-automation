"""SEO & live Thai horror legend researcher (filters movie PR & already-posted legends)."""
from __future__ import annotations

import logging
import re
import xml.etree.ElementTree as ET
from typing import Any

import requests

from engine.history_store import detect_legend_key, is_story_duplicate

logger = logging.getLogger(__name__)

GOOGLE_NEWS_GHOST_RSS = (
    "https://news.google.com/rss/search?"
    "q=%E0%B8%95%E0%B8%B3%E0%B8%99%E0%B8%B2%E0%B8%99%E0%B8%9C%E0%B8%B5%E0%B9%84%E0%B8%97%E0%B8%A2"
    "+OR+%E0%B8%84%E0%B8%A7%E0%B8%B2%E0%B8%A1%E0%B9%80%E0%B8%8A%E0%B8%B7%E0%B9%88%E0%B8%AD%E0%B9%82%E0%B8%9A%E0%B8%A3%E0%B8%B2%E0%B8%93"
    "+OR+%E0%B8%9C%E0%B8%B5%E0%B9%84%E0%B8%97%E0%B8%A2"
    "+OR+%E0%B8%AD%E0%B8%B2%E0%B8%96%E0%B8%A3%E0%B8%A3%E0%B8%9E%E0%B9%8C"
    "&hl=th&gl=TH&ceid=TH:th"
)

# Movie box-office / streaming PR phrases that make boring non-folklore stories
_MOVIE_PR_NOISE = (
    "รายได้",
    "ล้านบาท",
    "ทะลุร้อยล้าน",
    "netflix",
    "เข้าโรง",
    "บ็อกซ์ออฟฟิศ",
    "พระเอก",
    "นางเอก",
    "ผู้กำกับ",
    "รอบสื่อ",
    "เรื่องย่อ",
    "ตัวอย่างหนัง",
    "ฉายแสง",
)

# Deep Thai folklore & eerie legend seeds sorted by high audience curiosity
ACTIVE_SEO_WATCHLIST: list[dict[str, str]] = [
    {
        "topic": "พิธีผ่าจ้าน คืออะไร? ตำนานตัดขาดคนเป็นกับคนตาย ล้านนา",
        "matched_keyword": "ผ่าจ้าน",
        "source": "seo_watchlist_folklore",
    },
    {
        "topic": "ตำนานเสือสมิงเขาขวาง คืออะไร? เรื่องเล่าพรานป่ากับเสียงเรียกชื่อยามวิกาล",
        "matched_keyword": "เสือสมิง",
        "source": "seo_watchlist_folklore",
    },
    {
        "topic": "ตำนานแม่นาคพระโขนง ฉบับเรื่องเล่าชาวบ้าน อาถรรพ์มือยาวเก็บมะนาวใต้ถุนบ้าน",
        "matched_keyword": "แม่นาค",
        "source": "seo_watchlist_folklore",
    },
    {
        "topic": "ปู่โสมเฝ้าทรัพย์ คือใคร? อาถรรพ์ขุมทรัพย์โบราณอยุธยาและคำสาปผู้ลักลอบขุด",
        "matched_keyword": "ปู่โสม",
        "source": "seo_watchlist_folklore",
    },
    {
        "topic": "ผีกระสือ คืออะไร? เปิดตำนานความเชื่อและเหตุผลที่ห้ามตากผ้านอกบ้านกลางคืน",
        "matched_keyword": "กระสือ",
        "source": "seo_watchlist_folklore",
    },
    {
        "topic": "ผีปอบ คืออะไร? ที่มาความเชื่อเรื่องผิดครูและอาถรรพ์ว่านสมุนไพร",
        "matched_keyword": "ปอบ",
        "source": "seo_watchlist_folklore",
    },
    {
        "topic": "ตำนานผีหัวขาดทางโค้งเปลี่ยว ทำไมคนโบราณห้ามทักเมื่อเห็นเงาแปลกริมถนน",
        "matched_keyword": "ผีหัวขาด",
        "source": "seo_watchlist_folklore",
    },
    {
        "topic": "ผีอำกลางดึก คืออะไร? วิญญาณกดทับร่างหรือลางบอกเหตุร้ายตามความเชื่อโบราณ",
        "matched_keyword": "ผีอำ",
        "source": "seo_watchlist_folklore",
    },
    {
        "topic": "ทำไมโบราณห้ามเคาะจานข้าว? ที่มาความเชื่อเรื่องเปรตและวิญญาณหิวโหย",
        "matched_keyword": "เปรต",
        "source": "seo_watchlist_folklore",
    },
    {
        "topic": "นางตานี คือใคร? เหตุผลที่คนโบราณห้ามปลูกกล้วยตานีชิดตัวบ้าน",
        "matched_keyword": "นางตานี",
        "source": "seo_watchlist_folklore",
    },
    {
        "topic": "ผีกองกอย คืออะไร? ตำนานรอยเท้ากลับหลังในป่าลึกที่พรานป่าเตือนต่อกัน",
        "matched_keyword": "กองกอย",
        "source": "seo_watchlist_folklore",
    },
    {
        "topic": "ทำไมโบราณห้ามหวีผมหน้ากระจกตอนกลางคืน? ความเชื่อเรื่องขวัญและเงาสะท้อน",
        "matched_keyword": "กระจก",
        "source": "seo_watchlist_folklore",
    },
    {
        "topic": "ตำนานผีพรายน้ำ วังน้ำวน และความเชื่อเรื่องตัวตายตัวแทนริมคุ้งน้ำโบราณ",
        "matched_keyword": "พรายน้ำ",
        "source": "seo_watchlist_folklore",
    },
    {
        "topic": "ตำนานเมืองลับแล & ผีบังบด ทำไมคนหลงป่าห้ามรับของกินจากหญิงชุดไทยกลางหมอก",
        "matched_keyword": "บังบด",
        "source": "seo_watchlist_folklore",
    },
    {
        "topic": "ทำไมห้ามจุดธูป 1 ดอกและห้ามตอบรับเสียงเรียกชื่อตอนกลางคืน?",
        "matched_keyword": "ธูป",
        "source": "seo_watchlist_folklore",
    },
    {
        "topic": "อาถรรพ์ผีนางรำ & ชฎาโบราณ เรื่องเล่าหลังโรงละครไทยที่ห้ามใส่โดยไม่บอกกล่าว",
        "matched_keyword": "นางรำ",
        "source": "seo_watchlist_folklore",
    },
]

_TREND_KEYWORDS = (
    "ผ่าจ้าน",
    "เสือสมิง",
    "แม่นาค",
    "ปู่โสม",
    "กระสือ",
    "ปอบ",
    "นางตานี",
    "เปรต",
    "กองกอย",
    "ผีหัวขาด",
    "ผีอำ",
    "พรายน้ำ",
    "บังบด",
    "นางรำ",
    "กระจก",
    "ธูป",
    "ความเชื่อ",
    "ตำนาน",
)


def _clean_rss_title(raw: str) -> str:
    text = re.sub(r"\s*-\s*[^-]+$", "", raw or "").strip()
    return re.sub(r"\s+", " ", text)


def _is_movie_pr_noise(title: str) -> bool:
    low = (title or "").lower()
    return any(noise in low for noise in _MOVIE_PR_NOISE)


def fetch_trending_ghost_topics(limit: int = 12, timeout: int = 10) -> list[dict[str, str]]:
    """Queries Google News TH RSS for genuine folklore curiosity (skipping movie box-office PR)."""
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
                if not clean or clean in seen_topics or _is_movie_pr_noise(clean):
                    continue
                matched = next((kw for kw in _TREND_KEYWORDS if kw in clean), "เรื่องผี")
                if matched == "เรื่องผี":
                    continue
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


def pick_seo_ghost_topic(
    gemini_key: str = "",
    day_index: int = 0,
    history_records: list[dict[str, Any]] | None = None,
    posted_titles: list[str] | None = None,
) -> dict[str, Any]:
    """Selects an UNUSED folklore legend or trend, skipping already-posted topics."""
    candidates = [dict(s) for s in ACTIVE_SEO_WATCHLIST] + fetch_trending_ghost_topics(limit=12)

    # Filter out any legend/topic already posted in Git history or Facebook Page
    fresh_candidates: list[dict[str, Any]] = []
    seen_keys: set[str] = set()
    for c in candidates:
        title = str(c.get("topic", "")).strip()
        kw = detect_legend_key(title, str(c.get("matched_keyword", "")))
        if not title:
            continue
        dedup_sig = kw or title
        if dedup_sig in seen_keys:
            continue
        if is_story_duplicate(
            title,
            kw,
            history_records=history_records,
            posted_titles=posted_titles,
        ):
            continue
        seen_keys.add(dedup_sig)
        fresh_candidates.append(c)

    if fresh_candidates:
        # Prefer genuine trending folklore if unused; otherwise rotate through unused legends
        for item in fresh_candidates:
            if item.get("source") == "google_news_th" and item.get("matched_keyword") not in ("", "เรื่องผี"):
                return item
        return fresh_candidates[day_index % len(fresh_candidates)]

    return dict(ACTIVE_SEO_WATCHLIST[day_index % len(ACTIVE_SEO_WATCHLIST)])
