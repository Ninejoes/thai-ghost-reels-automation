"""Persistent posted-story ledger and cross-platform deduplication for Thai Ghost Reels."""
from __future__ import annotations

import json
import logging
import os
import re
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import requests

logger = logging.getLogger(__name__)

GRAPH_VERSION = "v27.0"
DEFAULT_HISTORY_PATH = Path(__file__).resolve().parent.parent / "history" / "posted_stories.json"

_GENERIC_TOKENS = frozenset({
    "คืออะไร",
    "ตำนาน",
    "ตำนานผี",
    "ผีไทย",
    "เรื่องผี",
    "ความเชื่อ",
    "โบราณ",
    "เรื่องเล่า",
    "อาถรรพ์",
    "เปิดตำนาน",
    "ทำไม",
    "ห้าม",
    "ตอนกลางคืน",
    "กลางคืน",
    "เงาร้อยเรื่อง",
    "ghost",
    "thai",
    "the",
    "radio",
    "หนังผี",
    "ที่คน",
    "และวิธี",
    "ป้องกัน",
    "โบราณห้าม",
    "ชาวบ้าน",
    "สยองขวัญ",
})

# Canonical legend roots so variants of the same folklore legend collide cleanly
CANONICAL_LEGEND_KEYS: tuple[str, ...] = (
    "หมอผี",
    "โหงพราย",
    "ผ่าจ้าน",
    "เสือสมิง",
    "กระสือ",
    "ปอบ",
    "เปรต",
    "เคาะจาน",
    "ตานี",
    "นางตานี",
    "กองกอย",
    "หวีผม",
    "กระจก",
    "แม่นาค",
    "นางนาค",
    "ปู่โสม",
    "ผีหัวขาด",
    "ผีอำ",
    "ธูป",
    "พรายน้ำ",
    "บังบด",
    "ลับแล",
    "ตัดเล็บ",
    "นางรำ",
    "กุมารทอง",
    "ธี่หยด",
    "สัปเหร่อ",
    "กิ่งแก้ว",
    "ข้างบ้าน",
)


def detect_legend_key(text: str, explicit_keyword: str = "") -> str:
    """Extracts a canonical Thai folklore root keyword from title/topic if recognized."""
    kw = (explicit_keyword or "").strip()
    if kw and kw not in _GENERIC_TOKENS:
        return kw
    low = (text or "").lower()
    for root in CANONICAL_LEGEND_KEYS:
        if root.lower() in low:
            return root
    return ""


def _meaningful_tokens(text: str) -> set[str]:
    raw = re.findall(r"[\u0E00-\u0E7FA-Za-z0-9]{3,}", (text or "").lower())
    return {t for t in raw if t not in _GENERIC_TOKENS}


def load_posted_records(history_path: Path | None = None) -> list[dict[str, Any]]:
    """Loads persisted history records from `history/posted_stories.json`."""
    path = history_path or DEFAULT_HISTORY_PATH
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        rows = data.get("posted") if isinstance(data, dict) else data
        if isinstance(rows, list):
            return [dict(r) for r in rows if isinstance(r, dict) and r.get("title")]
    except Exception as exc:
        logger.warning("Failed reading posted story history %s: %s", path, exc)
    return []


def fetch_facebook_posted_titles() -> list[str]:
    """Queries Facebook Page Reels and feed posts for live cross-platform deduplication."""
    page_id = os.environ.get("FB_PAGE_ID", "").strip()
    token = os.environ.get("FB_PAGE_TOKEN", "").strip()
    if not (page_id and token):
        return []

    titles: list[str] = []
    for edge, fields in (("video_reels", "title,description"), ("posts", "message")):
        try:
            r = requests.get(
                f"https://graph.facebook.com/{GRAPH_VERSION}/{page_id}/{edge}",
                params={"fields": fields, "limit": 30, "access_token": token},
                timeout=10,
            )
            if not r.ok:
                continue
            for row in r.json().get("data", []):
                for f in fields.split(","):
                    val = row.get(f)
                    if val:
                        first_line = str(val).splitlines()[0].strip()
                        if first_line:
                            titles.append(first_line)
        except Exception as exc:
            logger.debug("Facebook %s dedup check skipped: %s", edge, exc)
    return titles


def collect_posted_signatures(history_path: Path | None = None) -> tuple[list[dict[str, Any]], list[str]]:
    """Returns `(persisted_records, all_recent_titles)` combining Git history + live Facebook."""
    records = load_posted_records(history_path)
    titles = [str(r.get("title", "")).strip() for r in records if r.get("title")]
    fb_titles = fetch_facebook_posted_titles()
    for t in fb_titles:
        if t not in titles:
            titles.append(t)
    return records, titles


def is_story_duplicate(
    candidate_title: str,
    candidate_keyword: str = "",
    *,
    history_records: list[dict[str, Any]] | None = None,
    posted_titles: list[str] | None = None,
) -> bool:
    """Returns True if candidate legend/title overlaps a previously posted story."""
    cand_norm = re.sub(r"\s+", " ", (candidate_title or "").strip().lower())
    if not cand_norm:
        return False

    cand_key = detect_legend_key(candidate_title, candidate_keyword).lower()
    cand_tokens = _meaningful_tokens(candidate_title)

    prior_entries: list[tuple[str, str]] = []
    for rec in history_records or []:
        t = str(rec.get("title", "")).strip()
        k = str(rec.get("legend_key", "")).strip()
        if t:
            prior_entries.append((t, k))
    for t in posted_titles or []:
        if t:
            prior_entries.append((t, detect_legend_key(t)))

    for prev_title, prev_key in prior_entries:
        prev_norm = re.sub(r"\s+", " ", prev_title.strip().lower())
        if cand_norm == prev_norm:
            return True
        if len(cand_norm) >= 12 and len(prev_norm) >= 12 and (cand_norm in prev_norm or prev_norm in cand_norm):
            return True

        eff_prev_key = (prev_key or detect_legend_key(prev_title)).lower()
        if cand_key and eff_prev_key and cand_key == eff_prev_key:
            return True
        if cand_key and len(cand_key) >= 3 and cand_key in prev_norm:
            return True
        if eff_prev_key and len(eff_prev_key) >= 3 and eff_prev_key in cand_norm:
            return True

        prev_tokens = _meaningful_tokens(prev_title)
        if cand_tokens and prev_tokens:
            overlap = cand_tokens & prev_tokens
            ratio = len(overlap) / max(1, min(len(cand_tokens), len(prev_tokens)))
            if len(overlap) >= 2 or ratio >= 0.55:
                return True

    return False


def record_posted_story(
    *,
    title: str,
    category: str,
    legend_key: str = "",
    source: str = "automation",
    results: dict[str, str] | None = None,
    history_path: Path | None = None,
) -> Path:
    """Appends a newly published ghost story to the Git-backed ledger."""
    path = history_path or DEFAULT_HISTORY_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    records = load_posted_records(path)

    resolved_key = detect_legend_key(title, legend_key)
    entry = {
        "title": title.strip(),
        "legend_key": resolved_key,
        "category": category.strip(),
        "source": source,
        "published_at": datetime.now(ZoneInfo("Asia/Bangkok")).isoformat(timespec="seconds"),
        "facebook": (results or {}).get("facebook", ""),
        "youtube": (results or {}).get("youtube", ""),
        "tiktok": (results or {}).get("tiktok", ""),
    }

    norm_new = re.sub(r"\s+", " ", entry["title"].lower())
    filtered = [r for r in records if re.sub(r"\s+", " ", str(r.get("title", "")).lower()) != norm_new]
    filtered.append(entry)
    filtered = filtered[-200:]

    payload = {"posted": filtered}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    logger.info("Recorded posted ghost story to ledger (%s): %s [key=%s]", path, entry["title"], resolved_key)
    return path
