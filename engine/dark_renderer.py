"""Multi-layer 2D parallax & character-animated FFmpeg compositor for Thai Ghost Reels."""
from __future__ import annotations

import logging
import subprocess
from pathlib import Path

from PIL import Image

from engine.dark_scenes import ShotPlan, build_brand_hud_overlay, build_story_shot_plans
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


def _render_layered_shot(
    plan: ShotPlan,
    story: GhostStory,
    seg_dur: float,
    out_mp4: Path,
    work_dir: Path,
    assets_dir: Path,
    shot_idx: int,
) -> Path:
    """Renders one animated 1080x1920 shot with sweeping wide BG, moving characters & mist."""
    fonts_dir = assets_dir / "fonts"
    mist_path = assets_dir / "characters" / "mist_particles.png"
    hud_png = work_dir / f"hud_{shot_idx:02d}.png"
    build_brand_hud_overlay(
        hud_png,
        fonts_dir=fonts_dir,
        watermark_text="คลังหลอน",
        cover_title=story.title if plan.show_cover_title else None,
        cover_category=story.category if plan.show_cover_title else None,
        outro_hint=plan.is_outro,
    )

    with Image.open(plan.stage_path) as sim:
        stage_w, _ = sim.size
    max_x = max(0, stage_w - 1080)
    x0 = int(round(max(0.0, min(1.0, plan.pan_x_start_ratio)) * max_x))
    x1 = int(round(max(0.0, min(1.0, plan.pan_x_end_ratio)) * max_x))
    d_sec = max(1.0, seg_dur)

    inputs = ["-loop", "1", "-t", f"{seg_dur:.3f}", "-i", str(plan.stage_path)]
    filter_parts = [
        f"[0:v]fps=30,crop=w=1080:h=1920:x='{x0}+({x1 - x0})*(t/{d_sec:.3f})':y=0[bg0]"
    ]
    current_label = "bg0"
    in_idx = 1

    # Ghost cutout layer behind foreground hero (creeps/sways & fades in)
    if plan.ghost_char and plan.ghost_char.exists():
        inputs.extend(["-loop", "1", "-t", f"{seg_dur:.3f}", "-i", str(plan.ghost_char)])
        g_lbl = f"g_{shot_idx}"
        out_lbl = f"bg_g_{shot_idx}"
        fade_in = (
            f",fade=t=in:st={plan.ghost_fade_in:.2f}:d=1.4:alpha=1"
            if plan.ghost_fade_in > 0
            else ""
        )
        gx_dx = plan.ghost_x1 - plan.ghost_x0
        filter_parts.append(
            f"[{in_idx}:v]fps=30,scale=-1:{plan.ghost_height}{fade_in}[{g_lbl}]"
        )
        filter_parts.append(
            f"[{current_label}][{g_lbl}]overlay="
            f"x='{plan.ghost_x0}+({gx_dx})*(t/{d_sec:.3f})+6*sin(t*1.2)':"
            f"y='{plan.ghost_y}+6*sin(t*1.6)':format=auto[{out_lbl}]"
        )
        current_label = out_lbl
        in_idx += 1

    # Hero character foreground layer (calm breathing + gentle entrance glide)
    if plan.hero_char and plan.hero_char.exists():
        inputs.extend(["-loop", "1", "-t", f"{seg_dur:.3f}", "-i", str(plan.hero_char)])
        h_lbl = f"h_{shot_idx}"
        out_lbl = f"bg_h_{shot_idx}"
        hx_dx = plan.hero_x1 - plan.hero_x0
        filter_parts.append(f"[{in_idx}:v]fps=30,scale=-1:{plan.hero_height}[{h_lbl}]")
        filter_parts.append(
            f"[{current_label}][{h_lbl}]overlay="
            f"x='{plan.hero_x0}+({hx_dx})*(t/{d_sec:.3f})':"
            f"y='{plan.hero_y}+5*sin(t*2.1)':format=auto[{out_lbl}]"
        )
        current_label = out_lbl
        in_idx += 1

    # Drifting atmospheric mist & glowing warm dust motes
    if mist_path.exists():
        inputs.extend(["-loop", "1", "-t", f"{seg_dur:.3f}", "-i", str(mist_path)])
        m_lbl = f"m_{shot_idx}"
        out_lbl = f"bg_m_{shot_idx}"
        filter_parts.append(
            f"[{in_idx}:v]fps=30,crop=w=1080:h=1920:x='(t/{d_sec:.3f})*650':y=0[{m_lbl}]"
        )
        filter_parts.append(
            f"[{current_label}][{m_lbl}]overlay=0:0:format=auto[{out_lbl}]"
        )
        current_label = out_lbl
        in_idx += 1

    # Subtle top-center HUD watermark & opening sky title
    inputs.extend(["-loop", "1", "-t", f"{seg_dur:.3f}", "-i", str(hud_png)])
    filter_parts.append(
        f"[{current_label}][{in_idx}:v]overlay=0:0:format=auto,format=yuv420p[vout]"
    )

    cmd = [
        "ffmpeg", "-y", "-v", "error",
        *inputs,
        "-filter_complex", ";".join(filter_parts),
        "-map", "[vout]",
        "-t", f"{seg_dur:.3f}",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
        "-pix_fmt", "yuv420p",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True)
    return out_mp4


def render_ghost_video(
    story: GhostStory,
    beat_audios: list[Path],
    bgm_wav: Path,
    output_mp4: Path,
    work_dir: Path,
    fonts_dir: Path,
) -> Path:
    """Renders 1080x1920 cohesive multi-layer animated 2D folklore Ghost Reel."""
    assets_dir = fonts_dir.parent
    shot_plans = build_story_shot_plans(story, assets_dir)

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

    fade_sec = 0.60
    clip_paths: list[Path] = []
    clip_durations: list[float] = []
    for idx, (plan, dur) in enumerate(zip(shot_plans, voice_durs)):
        seg_dur = dur + (fade_sec if idx < len(shot_plans) - 1 else 0.4)
        seg_mp4 = work_dir / f"seg_{idx:02d}.mp4"
        _render_layered_shot(plan, story, seg_dur, seg_mp4, work_dir, assets_dir, idx)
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
    logger.info("Layered DODI-style Ghost Reel rendered: %s (%.1fs, %.1f MB)", output_mp4, total_voice, output_mp4.stat().st_size / (1024 * 1024))
    return output_mp4
