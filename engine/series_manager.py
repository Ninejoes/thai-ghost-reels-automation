"""Serialized Thai Ghost mini-series manager (capped strictly at MAX_SERIES_EPISODES = 3).

Turns a full 6-8+ beat legend into 2 or 3 connected short Reels (EP.1/3 -> EP.2/3 -> EP.3/3)
stored in `history/active_series.json`, keeping characters, story, and visual prompts continuous
across consecutive scheduled runs without ever exceeding 3 episodes per story.
"""
from __future__ import annotations

import json
import logging
from dataclasses import asdict
from pathlib import Path
from typing import Any

from engine.ghost_story_generator import GhostBeat, GhostStory

logger = logging.getLogger(__name__)

MAX_SERIES_EPISODES = 3
DEFAULT_SERIES_PATH = Path(__file__).resolve().parent.parent / "history" / "active_series.json"


def load_active_series(series_path: Path | None = None) -> dict[str, Any] | None:
    """Returns active unfinished series state, or None."""
    path = series_path or DEFAULT_SERIES_PATH
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not data.get("active"):
            return None
        total = min(MAX_SERIES_EPISODES, int(data.get("total_ep") or 0))
        nxt = int(data.get("next_ep") or 1)
        episodes = data.get("episodes") or []
        if total < 2 or nxt < 1 or nxt > total or len(episodes) < total:
            return None
        return data
    except Exception as exc:
        logger.warning("Failed reading active series state %s: %s", path, exc)
        return None


def _save_series_state(data: dict[str, Any], series_path: Path | None = None) -> None:
    path = series_path or DEFAULT_SERIES_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def clear_active_series(series_path: Path | None = None) -> None:
    path = series_path or DEFAULT_SERIES_PATH
    if path.is_file():
        try:
            _save_series_state({"active": False}, path)
        except Exception as exc:
            logger.warning("Failed clearing active series state %s: %s", path, exc)


def _split_beats_into_episodes(beats: list[GhostBeat]) -> list[list[GhostBeat]]:
    """Splits beats into at most MAX_SERIES_EPISODES (2 or 3) cohesive chunks."""
    n = len(beats)
    if n < 6:
        return [beats]
    if n >= 8:
        # Clean 3-part arc: Setup [0..2], Escalation [3..5], Finale [6..end]
        return [beats[:3], beats[3:6], beats[6:]]
    # 6-7 beats -> clean 2-part arc
    mid = n // 2
    return [beats[:mid], beats[mid:]]


def plan_series_from_story(story: GhostStory) -> dict[str, Any] | None:
    """Builds a serialized 2–3 episode state dict from a full GhostStory, or None if too short."""
    chunks = _split_beats_into_episodes(list(story.beats))
    if len(chunks) <= 1:
        return None
    chunks = chunks[:MAX_SERIES_EPISODES]
    total_ep = len(chunks)
    base_title = story.title.strip()
    episodes_payload: list[dict[str, Any]] = []

    for i, chunk in enumerate(chunks, start=1):
        ep_beats = [asdict(b) for b in chunk]
        is_last = i == total_ep
        if not is_last:
            # Append a short gripping cliffhanger beat linking straight to the next EP
            next_ep = i + 1
            ep_beats.append(
                asdict(
                    GhostBeat(
                        beat_id="cliffhanger",
                        badge=f"ต่อ EP.{next_ep}/{total_ep}",
                        headline=f"รอติดตาม EP.{next_ep}/{total_ep}",
                        visual_cue="Fade to dark lantern glow with lingering mist",
                        icon_name="eye",
                        highlight_lines=[f"ตอนต่อไป: EP.{next_ep}/{total_ep}"],
                        spoken_script=(
                            f"เรื่องยังไม่จบเพียงเท่านี้ครับ ปมที่แท้จริงกำลังจะเผยใน EP.{next_ep} ตอนหน้า "
                            f"กดติดตามเงาร้อยเรื่องไว้รอฟังต่อได้เลยครับ"
                        ),
                        visual_prompt=(chunk[-1].visual_prompt or "Dark moody Thai teak stilt house at twilight with lone flickering brass lantern in thick mist"),
                    )
                )
            )
        ep_label = f"EP.{i}/{total_ep}" + (" ตอนจบ" if is_last else "")
        ep_title = f"[{ep_label}] {base_title}"
        caption_body = (story.caption or story.summary or base_title).strip()
        ep_caption = f"{ep_title}\n\n{caption_body}"
        if not is_last:
            ep_caption += f"\n\nติดตามต่อใน EP.{i + 1}/{total_ep}"
        episodes_payload.append({
            "ep_num": i,
            "total_ep": total_ep,
            "badge": f"EP.{i}/{total_ep}",
            "title": ep_title,
            "caption": ep_caption,
            "beats": ep_beats,
        })

    return {
        "active": True,
        "base_title": base_title,
        "category": story.category,
        "theme": story.theme,
        "summary": story.summary,
        "hashtags": list(story.hashtags),
        "legend_key": str((story.metadata or {}).get("legend_key", "")),
        "source": str((story.metadata or {}).get("source", "series")),
        "total_ep": total_ep,
        "next_ep": 1,
        "episodes": episodes_payload,
    }


def build_story_for_episode(state: dict[str, Any], ep_num: int) -> GhostStory:
    """Reconstructs a GhostStory for the requested episode number (1..total_ep)."""
    total_ep = min(MAX_SERIES_EPISODES, int(state["total_ep"]))
    idx = max(0, min(total_ep - 1, ep_num - 1))
    ep_data = state["episodes"][idx]
    beats = [GhostBeat(**b) for b in ep_data["beats"]]
    return GhostStory(
        title=ep_data["title"],
        category=state.get("category", "ตำนานผีไทย"),
        theme=state.get("theme", "folklore"),
        summary=state.get("summary", ""),
        caption=ep_data["caption"],
        hashtags=list(state.get("hashtags", [])),
        beats=beats,
        metadata={
            "legend_key": state.get("legend_key", ""),
            "source": state.get("source", "series"),
            "series_ep": ep_num,
            "series_total": total_ep,
            "series_badge": ep_data.get("badge", f"EP.{ep_num}/{total_ep}"),
            "series_base_title": state.get("base_title", ""),
        },
    )


def pick_next_episode_or_plan(
    select_fresh_story_fn: Any,
    series_path: Path | None = None,
) -> tuple[GhostStory, dict[str, Any] | None]:
    """Returns ``(story_to_render, pending_series_state_or_None)``.

    Does NOT write `active_series.json` until `advance_series_after_publish()` is called!
    """
    existing = load_active_series(series_path)
    if existing:
        ep_num = int(existing["next_ep"])
        story = build_story_for_episode(existing, ep_num)
        logger.info("Continuing Ghost mini-series: %s", story.title)
        return story, existing

    fresh = select_fresh_story_fn()
    planned = plan_series_from_story(fresh)
    if not planned:
        return fresh, None
    ep1 = build_story_for_episode(planned, 1)
    logger.info("Starting new %d-EP Ghost mini-series: %s", planned["total_ep"], ep1.title)
    return ep1, planned


def advance_series_after_publish(
    series_state: dict[str, Any] | None,
    ep_num: int,
    series_path: Path | None = None,
) -> None:
    """Persists progress after a published episode; clears state after final EP (<= 3)."""
    if not series_state:
        return
    total_ep = min(MAX_SERIES_EPISODES, int(series_state.get("total_ep") or 1))
    if ep_num >= total_ep:
        clear_active_series(series_path)
        logger.info("Completed Ghost mini-series '%s' (%d/%d).", series_state.get("base_title"), ep_num, total_ep)
        return
    updated = dict(series_state)
    updated["active"] = True
    updated["next_ep"] = ep_num + 1
    _save_series_state(updated, series_path)
    logger.info(
        "Saved Ghost mini-series progress: next EP.%d/%d for '%s'.",
        ep_num + 1,
        total_ep,
        series_state.get("base_title"),
    )
