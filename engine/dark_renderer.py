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




def _editorial_lines(canvas, text, font_path, x, y, width, height, size, color, center=False):
    from PIL import ImageDraw, ImageFont
    import unicodedata
    draw = ImageDraw.Draw(canvas)
    text = ' '.join((text or '').split())
    for px in range(size, 23, -2):
        font = ImageFont.truetype(str(font_path), px)
        # Prefer complete phrases before splitting an unspaced Thai line.
        if px > (40 if size >= 60 else 34) and any(font.getlength(word) > width - 10 for word in text.split()):
            continue
        lines, part = [], ''
        for char in text:
            if font.getlength(part + char) > width - 10 and not unicodedata.category(char).startswith('M'):
                cut = part.rfind(' ')
                if cut < len(part) * .55:
                    cut = len(part)
                lines.append(part[:cut].strip())
                part = part[cut:].strip()
            part += char
        lines.append(part.strip())
        step = int(px * 1.48)
        if len(lines) > 1 and len(lines[-1]) < 5 and px > 36:
            continue
        if step * len(lines) <= height:
            break
    cap = max(1, height // step)
    if len(lines) > cap:
        lines = lines[:cap]
        lines[-1] = lines[-1][:-3] + '…'
    for j, line in enumerate(lines):
        left = x + (width - font.getlength(line)) / 2 if center else x
        top = y + (height - step * len(lines)) / 2 + j * step
        box = font.getbbox(line)
        draw.text((left, top + (step - box[3] - box[1]) / 2), line, font=font, fill=color)

_NOIR_GRADES = (
    # (name, tint_rgb, scrim_rgb, accent, text_color, top_title_pos)
    ("teal_moonlight", (12, 34, 42), (6, 12, 16), "#e84a3c", "#fff5e4", True),
    ("amber_lantern", (42, 24, 12), (14, 9, 6), "#ff9f43", "#fff4dd", True),
    ("sepia_portrait", (46, 34, 22), (15, 11, 8), "#e07a5f", "#fff6e5", False),
    ("blood_moon", (44, 12, 16), (14, 6, 8), "#ff5252", "#ffece8", True),
    ("cold_corridor", (16, 26, 38), (7, 10, 16), "#ff6b57", "#f2f7ff", False),
    ("indigo_rain", (20, 18, 42), (8, 7, 18), "#f4a261", "#fff4e6", True),
)


def _noir_frame(source, dest, fonts_dir, title, idx, count, style, ep_badge: str = ""):
    from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont, ImageOps
    import hashlib
    font = fonts_dir / 'Kanit-Bold.ttf'
    digest = int(hashlib.sha256(f"{title}|{idx}|{style}".encode("utf-8")).hexdigest()[:8], 16)
    grade_idx = (digest + style) % len(_NOIR_GRADES)
    _, tint_rgb, scrim_rgb, red, text_col, top_headline = _NOIR_GRADES[grade_idx]

    with Image.open(source) as image:
        raw = image.convert('RGB')
        # Subtle mood color grading + cinematic contrast (matching Image 1)
        raw = ImageEnhance.Color(raw).enhance(0.76)
        raw = ImageEnhance.Contrast(raw).enhance(1.16)
        cx_crop = 0.34 + 0.14 * ((idx + style) % 3)
        cy_crop = 0.40 + 0.08 * (idx % 2)
        frame = ImageOps.fit(raw, (1080, 1920), centering=(cx_crop, cy_crop))

    # Gentle atmospheric tint overlay
    tint_layer = Image.new('RGB', frame.size, tint_rgb)
    frame = Image.blend(frame, tint_layer, 0.22)

    # Dual cinematic top/bottom dark vignette scrim (keeps center haunting scene luminous)
    mask = Image.new('L', (1, 1920))
    if top_headline:
        mask.putdata([int(max(0, 215 - y * 0.28, min(200, (y - 1180) * 0.30))) for y in range(1920)])
    else:
        mask.putdata([int(max(0, 185 - y * 0.38, min(240, (y - 820) * 0.38))) for y in range(1920)])
    frame.paste(scrim_rgb, (0, 0, 1080, 1920), mask.resize(frame.size))

    d = ImageDraw.Draw(frame)
    # Sleek top-left brand mark "เงาร้อยเรื่อง." with crimson brush underline matching Image 1
    f_brand = ImageFont.truetype(str(font), 42)
    bw = int(f_brand.getlength("เงาร้อยเรื่อง"))
    d.text((78, 62), "เงาร้อยเรื่อง", font=f_brand, fill="#fff6e6")
    d.ellipse((78 + bw + 2, 98, 78 + bw + 12, 108), fill=red)
    d.arc((74, 102, 78 + bw + 14, 124), start=185, end=355, fill=red, width=5)

    # Optional serialized mini-series pill badge (EP.1/3 .. EP.3/3) in top-right corner
    if ep_badge:
        f_ep = ImageFont.truetype(str(font), 34)
        ew = int(f_ep.getlength(ep_badge))
        bx1 = 1004
        bx0 = bx1 - ew - 40
        d.rounded_rectangle((bx0, 62, bx1, 118), radius=24, fill=red, outline="#fff6e6", width=3)
        d.text((bx0 + 20, 68), ep_badge, font=f_ep, fill="#fff6e6")

    # Floating cinematic headline (no bulky card, clean upper placement matching reference — NO stray mid-frame bar!)
    if top_headline:
        _editorial_lines(frame, title, font, 76, 178, 928, 290, 94 if idx == 0 else 80, '#050608', idx % 2 == 1)
        _editorial_lines(frame, title, font, 72, 174, 928, 290, 94 if idx == 0 else 80, text_col, idx % 2 == 1)
    else:
        _editorial_lines(frame, title, font, 80, 1054, 920, 340, 88 if idx == 0 else 74, '#050608', True)
        _editorial_lines(frame, title, font, 76, 1050, 920, 340, 88 if idx == 0 else 74, text_col, True)

    # Subtle bottom chapter progress pips
    total_p = max(1, count)
    for k in range(total_p):
        x = 96 + int(k * 788 / total_p)
        d.rectangle((x, 1546, x + max(4, int(788 / total_p) - 10), 1552), fill=red if k <= idx else '#4e4b48')
    frame.save(dest)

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
    if ai_scenes is None:
        if os.environ.get("STRICT_AI_IMAGES_FAIL", "").strip().lower() == "true":
            raise RuntimeError("AI image generation failed and STRICT_AI_IMAGES_FAIL=true blocks fallback stock scenes")
        logger.warning("AI image generation unavailable/exhausted; falling back cleanly to cohesive still folklore scenes.")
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

    # Multi-shot cinematic horror rendering:
    # - Splits any narration beat >= 7.5s into 2-3 visual cuts (alternating angle/close-up or fresh scene!)
    # - Applies smooth slow Ken Burns drift + subtle film grain + candlelight vignette + lower-third headline
    if not voice_durs or len(scene_paths) != len(voice_durs) or any(d <= 0 for d in voice_durs):
        raise ValueError("Expected one nonempty narration track per ghost scene")
    # Keep the opening clear, then vary shot length by story and dramatic beat.
    style = sum(map(ord, story.title)) % 3
    fade_sec = (0.35, 0.45, 0.55)[style]
    clip_paths: list[Path] = []
    clip_durations: list[float] = []
    crop_cycle = ("full", "closeup_center", "pan_right", "closeup_upper", "pan_left")
    all_scene_pool = resolve_cohesive_still_scenes(story, scenes_dir)

    shot_counter = 0
    total_beats = max(1, len(scene_paths))
    for idx, (scene_img, dur) in enumerate(zip(scene_paths, voice_durs)):
        beat = story.beats[idx] if idx < len(story.beats) else None
        headline_txt = (beat.headline if beat else "") or ""
        pace = (5.5, 6.5, 7.5)[style]
        if beat and getattr(beat, "beat_id", "") in ("hook", "climax", "escalation"):
            pace = 4.5
        elif idx == total_beats - 1:
            pace = 8.0
        n_shots = min(3, max(1, int(dur / pace + 0.5)))
        sub_dur = dur / float(n_shots)
        for s_idx in range(n_shots):
            # First sub-shot shows the beat's primary painting; subsequent mid-narration cuts switch angle/alternate scene!
            if s_idx == 0:
                shot_img = scene_img
                crop_mode = "full" if idx == 0 or idx == total_beats - 1 else ("full", "pan_left", "pan_right")[(style + idx) % 3]
            elif ai_scenes is None and len(all_scene_pool) > 1:
                # Stock fallback mode: swap to a completely different painting mid-narration!
                shot_img = all_scene_pool[(idx + s_idx * 3) % len(all_scene_pool)]
                crop_mode = crop_cycle[1 + (idx + s_idx + style) % (len(crop_cycle) - 1)]
            else:
                # AI mode: cut to dramatic close-up / opposite pan framing while narrating!
                shot_img = scene_img
                crop_mode = crop_cycle[1 + (idx + s_idx + style) % (len(crop_cycle) - 1)]

            is_last_shot = (idx == len(scene_paths) - 1) and (s_idx == n_shots - 1)
            seg_dur = sub_dur + (fade_sec if not is_last_shot else 0.4)
            frame_png = work_dir / f"shot_{shot_counter:02d}.png"
            prog = (idx + (s_idx + 1) / float(n_shots)) / float(total_beats)
            ep_badge = str((story.metadata or {}).get("series_badge", "") or "")
            _noir_frame(shot_img, frame_png, fonts_dir, story.title if shot_counter == 0 else headline_txt, idx, total_beats, (style+shot_counter)%3, ep_badge=ep_badge)
            seg_mp4 = work_dir / f"seg_{shot_counter:02d}.mp4"
            # Smooth zero-jitter Ken Burns drift (overscale -> linear animated crop!) + subtle horror film texture
            pan_dir = 1 if ((shot_counter + style) % 2 == 0) else -1
            if pan_dir > 0:
                crop_expr = f"x='(iw-1080)*t/{max(1.0, seg_dur):.3f}':y='(ih-1920)*0.35'"
            else:
                crop_expr = f"x='(iw-1080)*(1-t/{max(1.0, seg_dur):.3f})':y='(ih-1920)*0.60'"
            vf = (
                f"scale=1160:2062:flags=lanczos,"
                f"crop=1080:1920:{crop_expr},"
                f"noise=alls=4:allf=t,"
                f"format=yuv420p"
            )
            subprocess.run(
                [
                    "ffmpeg", "-y", "-v", "error",
                    "-loop", "1", "-framerate", "30", "-i", str(frame_png),
                    "-t", f"{seg_dur:.3f}",
                    "-vf", vf,
                    "-r", "30",
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "19",
                    "-pix_fmt", "yuv420p",
                    str(seg_mp4),
                ],
                check=True,
            )
            clip_paths.append(seg_mp4)
            clip_durations.append(seg_dur)
            shot_counter += 1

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
