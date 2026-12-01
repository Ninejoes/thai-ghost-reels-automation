"""Clean still-scene 2D folklore video renderer (DODI-style steady cuts & crossfades)."""
from __future__ import annotations

import logging
import os
import subprocess
from pathlib import Path

from engine.ai_illustrator import generate_story_beat_images
from engine.dark_scenes import compose_still_scene_frame, resolve_cohesive_still_scenes
from engine.ghost_story_generator import GhostStory

logger = logging.getLogger(__name__)


def _probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", str(path),
        ],
        text=True,
    ).strip()
    return float(out)


def render_ghost_video(
    story: GhostStory,
    beat_audios: list[Path],
    bgm_wav: Path,
    output_mp4: Path,
    work_dir: Path,
    fonts_dir: Path,
) -> Path:
    """Renders 1080x1920 still-illustrated Ghost Reel changing cleanly at every beat."""
    scenes_dir = fonts_dir.parent / "scenes"
    ai_scenes = generate_story_beat_images(story, work_dir)
    if ai_scenes is None and os.environ.get("REQUIRE_AI_IMAGES", "").strip().lower() == "true":
        raise RuntimeError("AI image generation failed and REQUIRE_AI_IMAGES=true blocks fallback stock scenes")
    scene_paths = ai_scenes or resolve_cohesive_still_scenes(story, scenes_dir)

    concat_list = work_dir / "audio_concat.txt"
    concat_list.write_text("\n".join(f"file '{p.resolve()}'" for p in beat_audios), encoding="utf-8")
    voice_wav = work_dir / "voice_full.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-f", "concat", "-safe", "0", "-i", str(concat_list),
            "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2", str(voice_wav),
        ],
        check=True,
    )

    voice_durs = [_probe_duration(p) for p in beat_audios]
    total_voice = sum(voice_durs)

    mixed_wav = work_dir / "mixed_audio.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-v", "error",
            "-i", str(voice_wav),
            "-i", str(bgm_wav),
            "-filter_complex",
            "[0:a]volume=1.0[v];[1:a]volume=0.15[b];[v][b]amix=inputs=2:duration=first:dropout_transition=2[out]",
            "-map", "[out]", "-ar", "48000", "-ac", "2", str(mixed_wav),
        ],
        check=True,
    )

    # Render clean still-illustrated segments with gentle micro-zoom and smooth crossfades
    fade_sec = 0.45
    clip_paths: list[Path] = []
    clip_durations: list[float] = []
    for idx, (scene_img, dur) in enumerate(zip(scene_paths, voice_durs)):
        frame_png = work_dir / f"still_{idx:02d}.png"
        compose_still_scene_frame(
            scene_img,
            frame_png,
            fonts_dir=fonts_dir,
            watermark_text="เงาร้อยเรื่อง",
            cover_title=story.title if idx == 0 else None,
            cover_category=story.category if idx == 0 else None,
        )
        seg_dur = dur + (fade_sec if idx < len(scene_paths) - 1 else 0.4)
        seg_mp4 = work_dir / f"seg_{idx:02d}.mp4"
        # Clean 1.00 -> 1.04 ultra-subtle calm zoom so still paintings stay razor sharp
        frames = max(30, int(round(seg_dur * 30)))
        vf = (
            f"scale=1620:2880:flags=lanczos,"
            f"zoompan=z='min(zoom+0.00014,1.04)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps=30,"
            f"format=yuv420p"
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-loop", "1", "-i", str(frame_png),
                "-t", f"{seg_dur:.3f}",
                "-vf", vf,
                "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                "-pix_fmt", "yuv420p",
                str(seg_mp4),
            ],
            check=True,
        )
        clip_paths.append(seg_mp4)
        clip_durations.append(seg_dur)

    output_mp4.parent.mkdir(parents=True, exist_ok=True)
    if len(clip_paths) == 1:
        filter_str = "[0:v]copy[vout]"
    else:
        filters: list[str] = []
        cum_offset = 0.0
        prev_label = "0:v"
        for i in range(1, len(clip_paths)):
            cum_offset += clip_durations[i - 1] - fade_sec
            out_label = "vout" if i == len(clip_paths) - 1 else f"v{i}"
            filters.append(
                f"[{prev_label}][{i}:v]xfade=transition=fade:duration={fade_sec:.2f}:offset={cum_offset:.3f}[{out_label}]"
            )
            prev_label = out_label
        filter_str = ";".join(filters)

    cmd = ["ffmpeg", "-y", "-v", "error"]
    for cp in clip_paths:
        cmd.extend(["-i", str(cp)])
    cmd.extend(["-i", str(mixed_wav)])
    audio_idx = len(clip_paths)
    cmd.extend(
        [
            "-filter_complex", filter_str,
            "-map", "[vout]", "-map", f"{audio_idx}:a",
            "-t", f"{total_voice + 0.3:.3f}",
            "-r", "30",
            "-c:v", "libx264", "-profile:v", "high", "-level", "4.0",
            "-pix_fmt", "yuv420p", "-preset", "veryfast", "-crf", "20",
            "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart",
            str(output_mp4),
        ]
    )
    subprocess.run(cmd, check=True)
    logger.info("Clean still-scene Ghost Reel rendered: %s (%.1fs, %.1f MB)", output_mp4, total_voice, output_mp4.stat().st_size / (1024 * 1024))
    return output_mp4
