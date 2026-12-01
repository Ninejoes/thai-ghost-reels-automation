"""Full-bleed 1080x1920 smooth Ken Burns & crossfade video renderer via FFmpeg."""
from __future__ import annotations

import logging
import subprocess
from pathlib import Path

from engine.dark_scenes import prepare_composited_plate, resolve_story_scene_sequence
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


def _ken_burns_filter(duration_sec: float, shot_idx: int, fps: int = 30) -> str:
    """Smooth gentle pan/zoom expression without jitter (DODI calm storytelling drift)."""
    frames = max(fps, int(round(duration_sec * fps)))
    # Upscale cleanly first so zoompan smoothly interpolates subpixels without shaking
    mode = shot_idx % 4
    if mode == 0:
        # Gentle slow zoom-in centered
        z_expr = "min(zoom+0.00035,1.10)"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif mode == 1:
        # Gentle zoom-out from 1.09 -> 1.00
        z_expr = "if(lte(zoom,1.0),1.09,max(1.00,zoom-0.00032))"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = "ih/2-(ih/zoom/2)"
    elif mode == 2:
        # Subtle upward drift with slight zoom
        z_expr = "1.06"
        x_expr = "iw/2-(iw/zoom/2)"
        y_expr = f"(ih-ih/zoom)*0.65 - (on/{frames})*(ih-ih/zoom)*0.35"
    else:
        # Subtle horizontal drift across scene
        z_expr = "1.06"
        x_expr = f"(iw-iw/zoom)*0.25 + (on/{frames})*(iw-iw/zoom)*0.50"
        y_expr = "ih/2-(ih/zoom/2)"

    return (
        f"scale=2160:3840:flags=bicubic,"
        f"zoompan=z='{z_expr}':x='{x_expr}':y='{y_expr}':d={frames}:s=1080x1920:fps={fps},"
        f"format=yuv420p"
    )


def render_ghost_video(
    story: GhostStory,
    beat_audios: list[Path],
    bgm_wav: Path,
    output_mp4: Path,
    work_dir: Path,
    fonts_dir: Path,
) -> Path:
    """Renders 1080x1920 full-bleed 2D folklore Reel with Ken Burns & xfade transitions."""
    scenes_dir = fonts_dir.parent / "scenes"
    scene_paths = resolve_story_scene_sequence(story, scenes_dir)

    # Concatenate beat voice WAVs cleanly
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

    # Mix voice + gentle eerie ambient BGM (-18dB)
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

    # Composite each scene plate & render smooth animated clip segments
    fade_sec = 0.65
    clip_paths: list[Path] = []
    clip_durations: list[float] = []
    for idx, (scene_img, dur) in enumerate(zip(scene_paths, voice_durs)):
        plate_png = work_dir / f"plate_{idx:02d}.png"
        prepare_composited_plate(
            scene_img,
            plate_png,
            fonts_dir=fonts_dir,
            watermark_text="คลังหลอน",
            cover_title=story.title if idx == 0 else None,
            cover_category=story.category if idx == 0 else None,
        )
        # Add fade overlap budget on non-final segments so xfade preserves exact total voice length
        seg_dur = dur + (fade_sec if idx < len(scene_paths) - 1 else 0.4)
        seg_mp4 = work_dir / f"seg_{idx:02d}.mp4"
        vf = _ken_burns_filter(seg_dur, idx)
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-loop", "1", "-i", str(plate_png),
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

    # Chain smooth crossfades across all segments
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
    logger.info("DODI-style 2D Ghost Reel rendered: %s (%.1fs, %.1f MB)", output_mp4, total_voice, output_mp4.stat().st_size / (1024 * 1024))
    return output_mp4
