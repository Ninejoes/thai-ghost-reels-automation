"""Master orchestrator for Thai Ghost Reels generation and multi-platform publishing."""
from __future__ import annotations

import logging
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from engine.dark_audio import generate_dark_ambient_bgm, synthesize_ghost_beat_audio
from engine.dark_renderer import render_ghost_video
from engine.ghost_story_generator import select_ghost_story
from engine.history_store import record_posted_story
from engine.publishers import publish_all_channels

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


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
        story = select_ghost_story(topic_prompt=topic_prompt, api_key=gemini_key)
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
                record_posted_story(
                    title=story.title,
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
