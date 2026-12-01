"""Dark Ghost Story 1080x1920 vertical video renderer using Chrome Headless + FFmpeg."""
from __future__ import annotations

import logging
import os
import re
import subprocess
from pathlib import Path

from engine.dark_scenes import build_beat_shot_html, build_cover_html
from engine.ghost_story_generator import GhostStory

logger = logging.getLogger(__name__)


def _find_chrome_binary() -> str:
    env_bin = os.environ.get("CHROME_PATH", "").strip()
    if env_bin and Path(env_bin).exists():
        return env_bin
    for candidate in ("/usr/bin/google-chrome", "/usr/bin/chromium", "/usr/bin/chromium-browser"):
        if Path(candidate).exists():
            return candidate
    raise RuntimeError("No Chrome/Chromium binary found (set CHROME_PATH)")


def _probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def _split_subtitle_chunks(text: str, count: int) -> list[str]:
    clean = " ".join(text.split())
    if count <= 1 or len(clean) <= 38:
        return [clean] * max(1, count)
    words = clean.split(" ")
    if len(words) < count:
        step = max(1, len(clean) // count)
        return [clean[i * step : (i + 1) * step if i < count - 1 else len(clean)].strip() or clean for i in range(count)]
    chunks: list[str] = []
    per = max(1, len(words) // count)
    for i in range(count):
        start = i * per
        end = len(words) if i == count - 1 else (i + 1) * per
        chunks.append(" ".join(words[start:end]) or clean)
    return chunks


def _render_html_to_png(html_str: str, png_path: Path, work_dir: Path, chrome_bin: str) -> Path:
    html_file = work_dir / f"{png_path.stem}.html"
    html_file.write_text(html_str, encoding="utf-8")
    subprocess.run(
        [
            chrome_bin,
            "--headless",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            "--window-size=1080,1920",
            "--force-device-scale-factor=1",
            f"--screenshot={png_path}",
            f"file://{html_file.resolve()}",
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    html_file.unlink(missing_ok=True)
    return png_path


def render_ghost_video(
    story: GhostStory,
    beat_audios: list[Path],
    bgm_wav: Path,
    output_mp4: Path,
    work_dir: Path,
    fonts_dir: Path,
) -> Path:
    """Renders distinct Frame-0 cover + multi-shot dark mystery Reel with ambient mix."""
    chrome_bin = _find_chrome_binary()
    shots_dir = work_dir / "shots"
    shots_dir.mkdir(parents=True, exist_ok=True)

    # Concatenate beat narrations cleanly
    concat_list = work_dir / "audio_concat.txt"
    concat_list.write_text(
        "\n".join(f"file '{p.resolve()}'" for p in beat_audios),
        encoding="utf-8",
    )
    voice_wav = work_dir / "voice_full.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", str(voice_wav),
        ],
        check=True,
    )

    # Frame-0 distinct cover card (0.7s crisp intro cover)
    cover_png = shots_dir / "shot_000_cover.png"
    _render_html_to_png(build_cover_html(story, fonts_dir), cover_png, work_dir, chrome_bin)
    shot_entries: list[tuple[Path, float]] = [(cover_png, 0.7)]

    voice_durs = [_probe_duration(p) for p in beat_audios]
    total_voice = sum(voice_durs)

    shot_counter = 1
    for beat, b_dur in zip(story.beats, voice_durs):
        # Allocate first beat slightly shorter visually so 0.7s cover doesn't drift voice sync
        eff_dur = max(1.5, b_dur - 0.7) if shot_counter == 1 else b_dur
        n_shots = max(2, round(eff_dur / 3.4))
        sub_dur = eff_dur / n_shots
        sub_texts = _split_subtitle_chunks(beat.spoken_script, n_shots)
        for s_idx, sub_line in enumerate(sub_texts):
            png = shots_dir / f"shot_{shot_counter:03d}.png"
            html_str = build_beat_shot_html(story, beat, sub_line, s_idx, fonts_dir)
            _render_html_to_png(html_str, png, work_dir, chrome_bin)
            shot_entries.append((png, sub_dur))
            shot_counter += 1

    # Assemble slideshow via FFmpeg concat demuxer
    ffconcat = work_dir / "slides.ffconcat"
    lines = ["ffconcat version 1.0"]
    for png, dur in shot_entries:
        lines.append(f"file '{png.resolve()}'")
        lines.append(f"duration {dur:.3f}")
    lines.append(f"file '{shot_entries[-1][0].resolve()}'")
    ffconcat.write_text("\n".join(lines) + "\n", encoding="utf-8")

    # Mix normalized narration + subtle creepy ambient BGM (-18dB)
    mixed_wav = work_dir / "mixed_audio.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(voice_wav),
            "-i", str(bgm_wav),
            "-filter_complex",
            "[0:a]volume=1.0[v];[1:a]volume=0.16[b];[v][b]amix=inputs=2:duration=first:dropout_transition=2[out]",
            "-map", "[out]", "-ar", "48000", "-ac", "2", str(mixed_wav),
        ],
        check=True,
    )

    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "concat", "-safe", "0", "-i", str(ffconcat),
            "-i", str(mixed_wav),
            "-t", f"{total_voice + 0.3:.3f}",
            "-vf", "fps=30,format=yuv420p",
            "-c:v", "libx264", "-profile:v", "high", "-level", "4.0",
            "-preset", "veryfast", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart",
            str(output_mp4),
        ],
        check=True,
    )
    logger.info("Ghost Reel rendered: %s (%.1fs, %.1f MB)", output_mp4, total_voice, output_mp4.stat().st_size / (1024 * 1024))
    return output_mp4
