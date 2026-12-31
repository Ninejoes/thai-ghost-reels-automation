"""Master orchestrator for Thai Ghost Reels generation and multi-platform publishing."""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from dataclasses import replace

from engine.ai_illustrator import generate_beat_illustration
from engine.dark_audio import generate_dark_ambient_bgm, synthesize_ghost_beat_audio
from engine.dark_renderer import render_ghost_video
from engine.dark_scenes import resolve_cohesive_still_scenes
from engine.ghost_story_generator import select_ghost_story, select_seo_ghost_story_for_photo_post
from engine.history_store import record_posted_story
from engine.photo_post import build_ghost_photo_story_caption, render_ghost_photo_card
from engine.publishers import notify_ghost_caption, publish_all_channels, publish_facebook_photo_post

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)



def _prepare_discussion(item, history, publishing):
    """Compare final titles before TTS. Avoid repeating a closing prompt on nearby posts."""
    import re
    import unicodedata
    from dataclasses import replace
    from difflib import SequenceMatcher

    def key(value):
        value = unicodedata.normalize("NFKC", str(value or "")).casefold()
        value = re.sub(r"(?<=\d),(?=\d{3}\b)", "", value)
        value = re.sub(r"(?<!\d)\.|\.(?!\d)", "", value)
        return "".join(c for c in value if unicodedata.category(c)[0] in "LMN" or c in "+-−×÷%/=.")

    title = key(item.title)
    previous = list(dict.fromkeys(key(t) for t in history if t))
    if publishing:
        for old in previous:
            if not old:
                continue
            same_values = re.findall(r"\d+|[+−×÷%/=.-]", title) == re.findall(r"\d+|[+−×÷%/=.-]", old)
            if title == old or (same_values and min(len(title), len(old)) >= 18 and
                                SequenceMatcher(None, title, old, autojunk=False).ratio() >= 0.94):
                print("Skipped duplicate before rendering:", item.title)
                raise SystemExit(0)

    def clean(value):
        value = re.sub(r"\s*\(?พิมพ์(?:คำว่า)?\s*['“\"]?สาธุ[^)\n]*\)?", "", str(value or ""))
        return re.sub(r"(?:กดลิงก์|ดูลิงก์|ลิงก์[^\n]{0,25})ในคอมเมนต์แรก[^\n]*|(?:ลอง)?พิมพ์(?:ตอบ|คุยกัน|ความเห็น|มุมมอง)[^\n]*|กดติดตาม[^\n]*", "", value).strip()

    caption = clean(item.caption) or item.summary or item.title
    beats = list(item.beats)
    if not beats:
        raise ValueError("Empty video script")
    last = beats[-1]
    closing = clean(last.spoken_script) or item.summary or item.title
    prompts = {"เสียง|เรียก|เคาะ":"ถ้าได้ยินเสียงนั้น คุณจะขานรับหรือรอฟังก่อน เพราะอะไร?","บ้าน|ห้อง|เรือน":"ถ้าอยู่ในบ้านหลังนี้ คุณจะเริ่มหาคำตอบจากตรงไหน?","ป่า|เขา":"ถ้าเจอเหตุการณ์นี้กลางป่า คุณจะตัดสินใจยังไง?",".*":"เบาะแสไหนทำให้คุณเริ่มสงสัยตอนจบ?"}
    focus = next(q for pattern, q in prompts.items() if re.search(pattern, item.title))
    choices = [focus, "ถ้าเปลี่ยนตอนจบได้ คุณจะเปลี่ยนตรงไหน?", "ตอนฟังครั้งแรก คุณคิดว่าเกิดอะไรขึ้น?", ""]
    from datetime import datetime
    from zoneinfo import ZoneInfo
    now = datetime.now(ZoneInfo("Asia/Bangkok"))
    slots = [740,1270]
    slot = min(range(len(slots)), key=lambda n: abs(slots[n] - now.hour * 60 - now.minute))
    question = choices[(now.toordinal() + slot) % len(choices)]
    if any(mark in closing for mark in ("?", "？", "ไหม", "หรือเปล่า", "อย่างไรบ้าง", "ยังไงบ้าง")) or re.search(r"บทสวด|คาถา|อธิษฐาน", item.title + str(getattr(item, "category", ""))):
        question = ""
    # Ignore URLs and hashtags when detecting an existing discussion prompt.
    prose = re.sub(r"https?://\S+|#\S+", "", caption).strip()
    asked = re.search(r"[?？]|(?:ไหม|มั้ย|หรือเปล่า|อย่างไร|ยังไง|แบบไหน|วิธีไหน|เท่าไร|เท่าไหร่|ใครบ้าง|ตรงไหน)(?:กัน|บ้าง|ดี|นะ|ครับ|คะ|ค่ะ|จ๊ะ|จ้ะ)*\s*$", prose, re.MULTILINE)
    if question and not asked and key(question) not in key(caption):
        if len(closing) + len(question) < 180:
            closing += " " + question
        body, sep, tags = caption.partition("\n#")
        caption = body.rstrip() + "\n\n" + question + ("\n\n#" + tags if sep else "")
    fields = {"spoken_script": closing}
    for field in ("headline", "bullet", "tag"):
        if hasattr(last, field):
            fields[field] = clean(getattr(last, field))
    if hasattr(last, "highlight_lines") and last.highlight_lines:
        fields["highlight_lines"] = [text for line in last.highlight_lines if (text := clean(line))]
    beats[-1] = replace(last, **fields)
    return replace(item, caption=caption, beats=beats)


def run_ghost_pipeline(
    topic_prompt: str | None = None,
    output_path: Path | None = None,
    publish: bool = False,
) -> dict[str, str]:
    """Generates a 1080x1920 Thai ghost story Reel and optionally publishes it."""
    repo_root = Path(__file__).resolve().parent.parent
    fonts_dir = repo_root / "assets" / "fonts"
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()

    with tempfile.TemporaryDirectory(prefix="thai-ghost-reel-") as tmp_str:
        work_dir = Path(tmp_str)

        logger.info("Stage 1: Selecting Thai horror story...")
        series_mode = os.environ.get("GHOST_SERIES_MODE", "on").strip().lower() not in ("off", "0", "false")
        series_state = None
        if series_mode and not (topic_prompt or "").strip():
            from engine.series_manager import pick_next_episode_or_plan
            story, series_state = pick_next_episode_or_plan(
                lambda: select_ghost_story(topic_prompt=None, api_key=gemini_key)
            )
        else:
            story = select_ghost_story(topic_prompt=topic_prompt, api_key=gemini_key)
        is_continuation = bool((story.metadata or {}).get("series_ep", 1) > 1)
        from engine.history_store import collect_posted_signatures
        story = _prepare_discussion(story, collect_posted_signatures()[1] if (publish and not is_continuation) else [], publish and not is_continuation)
        logger.info("Story selected: %s [%s]", story.title, story.category)

        logger.info("Stage 2: Synthesizing dramatic Thai horror narration...")
        beat_audios: list[Path] = []
        total_voice_dur = 0.0
        for idx, beat in enumerate(story.beats):
            wav = work_dir / f"beat_{idx:02d}_{beat.beat_id}.wav"
            synthesize_ghost_beat_audio(beat.spoken_script, wav, work_dir)
            dur = float(
                subprocess.check_output(
                    [
                        "ffprobe", "-v", "error", "-show_entries", "format=duration",
                        "-of", "default=noprint_wrappers=1:nokey=1", str(wav),
                    ],
                    text=True,
                ).strip()
            )
            total_voice_dur += dur
            beat_audios.append(wav)

        logger.info("Stage 3: Synthesizing procedural dark ambient BGM (%.1fs)...", total_voice_dur)
        bgm_wav = work_dir / "dark_bgm.wav"
        generate_dark_ambient_bgm(total_voice_dur + 4.0, bgm_wav)

        logger.info("Stage 4: Rendering 1080x1920 dark horror Reel...")
        temp_mp4 = work_dir / "ghost_reel.mp4"
        render_ghost_video(story, beat_audios, bgm_wav, temp_mp4, work_dir, fonts_dir)

        final_output = output_path or (repo_root / "outputs" / "ghost-reel.mp4")
        final_output.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(temp_mp4, final_output)

        results = {"facebook": "render_only", "youtube": "render_only", "tiktok": "render_only"}
        if publish:
            logger.info("Stage 5: Publishing across Facebook, YouTube & TikTok...")
            results = publish_all_channels(final_output, story)
            if any(str(v).startswith("http") or str(v).startswith("v_inbox") for v in results.values()):
                ep_num = int((story.metadata or {}).get("series_ep", 1))
                ep_total = int((story.metadata or {}).get("series_total", 1))
                if series_state:
                    from engine.series_manager import advance_series_after_publish
                    advance_series_after_publish(series_state, ep_num)
                if not series_state or ep_num >= ep_total:
                    record_title = str((story.metadata or {}).get("series_base_title") or story.title)
                    record_posted_story(
                        title=record_title,
                        category=story.category,
                        legend_key=str((story.metadata or {}).get("legend_key", "")),
                        source=str((story.metadata or {}).get("source", "automation")),
                        results=results,
                    )

        return {
            "title": story.title,
            "category": story.category,
            "video_path": str(final_output),
            "video_size": str(final_output.stat().st_size),
            "duration": f"{total_voice_dur:.1f}s",
            "facebook": results["facebook"],
            "youtube": results["youtube"],
            "tiktok": results["tiktok"],
        }


def run_ghost_photo_post_pipeline(
    topic_prompt: str | None = None,
    output_path: Path | None = None,
    publish: bool = False,
    history_path: Path | None = None,
) -> dict[str, str]:
    """Generates a 1080x1350 SEO Thai Ghost story photo card and publishes to Facebook Page."""
    repo_root = Path(__file__).resolve().parent.parent
    fonts_dir = repo_root / "assets" / "fonts"
    gemini_key = os.environ.get("GEMINI_API_KEY", "").strip()
    cf_acc = os.environ.get("CF_ACCOUNT_ID", "").strip()
    cf_tok = os.environ.get("CF_API_TOKEN", "").strip()

    with tempfile.TemporaryDirectory(prefix="thai-ghost-photo-") as tmp_str:
        work_dir = Path(tmp_str)
        story = select_seo_ghost_story_for_photo_post(
            topic_prompt=topic_prompt,
            api_key=gemini_key,
            history_path=history_path,
        )
        logger.info("Ghost Photo Post selected: %s [%s]", story.title, story.category)

        scene_img: Path | None = None
        if cf_acc and cf_tok and story.beats:
            try:
                b0 = story.beats[0]
                prompt = (b0.visual_prompt or f"{b0.headline}, {b0.visual_cue}, {story.category}").strip()
                scene_img = generate_beat_illustration(prompt, work_dir / "hero_art.jpg", cf_acc, cf_tok)
            except Exception as exc:
                logger.warning("AI photo art fallback to local scene: %s", exc)
        if not scene_img:
            candidates = resolve_cohesive_still_scenes(story, repo_root / "assets" / "scenes")
            if candidates:
                scene_img = candidates[0]

        final_output = output_path or (repo_root / "outputs" / "ghost-photo-post.png")
        render_ghost_photo_card(
            story=story,
            scene_image=scene_img,
            fonts_dir=fonts_dir,
            output_path=final_output,
        )

        photo_caption = build_ghost_photo_story_caption(story)
        fb_status = "render_only"
        if publish:
            fb_status = publish_facebook_photo_post(final_output, story, caption_override=photo_caption)
            notify_story = replace(story, caption=photo_caption)
            results = {"facebook": fb_status, "youtube": "skip_photo_post", "tiktok": "skip_photo_post"}
            notify_ghost_caption(notify_story, results)
            if str(fb_status).startswith("http"):
                record_posted_story(
                    title=story.title,
                    category=story.category,
                    legend_key=str((story.metadata or {}).get("legend_key", "")),
                    source=str((story.metadata or {}).get("source", "photo_post_seo")),
                    results=results,
                    history_path=history_path,
                )

        return {
            "title": story.title,
            "category": story.category,
            "image_path": str(final_output),
            "image_size": str(final_output.stat().st_size),
            "facebook": fb_status,
        }
