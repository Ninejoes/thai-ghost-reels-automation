"""Cohesive still-scene storyboard selector & minimal DODI-style HUD overlay."""
from __future__ import annotations

import hashlib
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from engine.ghost_story_generator import GhostStory

WORLD_SCENE_SEQUENCES: dict[str, list[str]] = {
    "krasue": [
        "stilt_house_lantern.jpg",
        "stilt_house.jpg",
        "lonely_road.jpg",
        "banyan_shrine_dusk.jpg",
        "lantern_walker.jpg",
    ],
    "pob": [
        "banyan_shrine_dusk.jpg",
        "stilt_house.jpg",
        "dorm_hallway.jpg",
        "banyan_shrine.jpg",
        "river_pagoda_dusk.jpg",
    ],
    "preta": [
        "stilt_house_lantern.jpg",
        "river_pagoda_dusk.jpg",
        "banyan_shrine_dusk.jpg",
        "lantern_walker.jpg",
        "stilt_house.jpg",
    ],
    "tani": [
        "stilt_house.jpg",
        "lonely_road.jpg",
        "stilt_house_lantern.jpg",
        "banyan_shrine.jpg",
        "lantern_walker.jpg",
    ],
    "kongkoi": [
        "lonely_road.jpg",
        "banyan_shrine.jpg",
        "lantern_walker.jpg",
        "river_pagoda_dusk.jpg",
        "stilt_house.jpg",
    ],
    "mirror": [
        "antique_mirror.jpg",
        "stilt_house_lantern.jpg",
        "lantern_walker.jpg",
        "banyan_shrine_dusk.jpg",
        "river_pagoda_dusk.jpg",
    ],
}

ICON_TO_FALLBACK = {
    "krasue": "stilt_house_lantern.jpg",
    "village": "stilt_house.jpg",
    "night_path": "lonely_road.jpg",
    "shrine": "banyan_shrine_dusk.jpg",
    "lantern": "lantern_walker.jpg",
    "river": "river_pagoda_dusk.jpg",
    "mirror": "antique_mirror.jpg",
}


def resolve_cohesive_still_scenes(story: GhostStory, scenes_dir: Path) -> list[Path]:
    """Maps each folklore beat to a varied, non-repeating 1080x1920 2D Thai illustration."""
    all_files = sorted(
        p for p in scenes_dir.iterdir() if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png"}
    ) if scenes_dir.is_dir() else []
    fallback = scenes_dir / "stilt_house.jpg"
    seed = int.from_bytes(hashlib.sha256((story.title or "ghost").encode("utf-8")).digest()[:4], "big")

    title_low = f"{story.title} {story.category}".lower()
    if "กระสือ" in title_low:
        world = "krasue"
    elif "ปอบ" in title_low:
        world = "pob"
    elif "เปรต" in title_low or "เคาะจาน" in title_low:
        world = "preta"
    elif "ตานี" in title_low or "กล้วย" in title_low:
        world = "tani"
    elif "กองกอย" in title_low or "พราน" in title_low:
        world = "kongkoi"
    elif "กระจก" in title_low or "หวีผม" in title_low:
        world = "mirror"
    else:
        world = ""

    # Prioritize world-matching scenes first, then rotate through ALL 18 scenes so consecutive clips stay fresh!
    ordered: list[Path] = []
    if world:
        for fn in WORLD_SCENE_SEQUENCES[world]:
            p = scenes_dir / fn
            if p.exists() and p not in ordered:
                ordered.append(p)
    else:
        for beat in story.beats:
            fn = ICON_TO_FALLBACK.get(beat.icon_name, "")
            p = scenes_dir / fn if fn else None
            if p and p.exists() and p not in ordered:
                ordered.append(p)

    # Rotate remaining scenes deterministically by story hash so 8-beat stories never repeat the same 5 images
    extras = [p for p in all_files if p not in ordered]
    if extras:
        off = seed % len(extras)
        ordered.extend(extras[off:] + extras[:off])
    if not ordered:
        ordered = [fallback]

    paths: list[Path] = []
    for idx in range(len(story.beats)):
        paths.append(ordered[idx % len(ordered)])
    return paths


def _draw_shadow_text(
    draw: ImageDraw.ImageDraw,
    pos: tuple[float, float],
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
) -> None:
    x, y = pos
    for dx, dy in ((0, 3), (2, 2), (-2, 2), (0, -1)):
        draw.text((x + dx, y + dy), text, font=font, fill=(0, 0, 0, 185), anchor="ma")
    draw.text((x, y), text, font=font, fill=fill, anchor="ma")


def _wrap_thai_lines(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    clean = " ".join((text or "").strip().split())
    if not clean:
        return []
    if font.getlength(clean) <= max_width:
        return [clean]
    tokens: list[str]
    try:
        from pythainlp.tokenize import word_tokenize  # type: ignore

        tokens = [t for t in word_tokenize(clean, engine="newmm") if t]
    except Exception:
        words = clean.split(" ")
        if len(words) > 1:
            tokens = [w + " " for w in words[:-1]] + [words[-1]]
        else:
            # Cluster-safe midpoint fallback (never split leading vowels or tone marks)
            lead = set("เแโใไ")
            comb = set("\u0e30\u0e31\u0e32\u0e33\u0e34\u0e35\u0e36\u0e37\u0e38\u0e39\u0e3a\u0e45\u0e46\u0e47\u0e48\u0e49\u0e4a\u0e4b\u0e4c\u0e4d\u0e4e")
            mid = len(clean) // 2
            while mid > 6 and (clean[mid] in comb or clean[mid - 1] in lead):
                mid -= 1
            return [clean[:mid].strip(), clean[mid:].strip()]

    lines: list[str] = []
    cur = ""
    for tok in tokens:
        trial = cur + tok
        if font.getlength(trial.rstrip()) <= max_width or not cur:
            cur = trial
        else:
            lines.append(cur.strip())
            cur = tok.lstrip()
    if cur.strip():
        lines.append(cur.strip())
    return lines[:2]


def compose_still_scene_frame(
    scene_path: Path,
    out_png: Path,
    fonts_dir: Path,
    watermark_text: str = "เงาร้อยเรื่อง",
    cover_title: str | None = None,
    cover_category: str | None = None,
    beat_headline: str | None = None,
    progress_frac: float | None = None,
    crop_mode: str = "full",
) -> Path:
    """Composites cinematic vignette, gold watermark, lower-third beat headline & progress bar over art."""
    base = Image.open(scene_path).convert("RGBA")
    if base.size != (1080, 1920):
        base = base.resize((1080, 1920), Image.Resampling.LANCZOS)

    # Alternate dramatic close-up crops for mid-narration shot changes (keeps cuts sharp & fresh!)
    if crop_mode == "closeup_center":
        crop_box = (110, 190, 970, 1718)
        base = base.crop(crop_box).resize((1080, 1920), Image.Resampling.LANCZOS)
    elif crop_mode == "closeup_upper":
        crop_box = (80, 40, 1000, 1675)
        base = base.crop(crop_box).resize((1080, 1920), Image.Resampling.LANCZOS)
    elif crop_mode == "pan_left":
        crop_box = (0, 120, 860, 1648)
        base = base.crop(crop_box).resize((1080, 1920), Image.Resampling.LANCZOS)
    elif crop_mode == "pan_right":
        crop_box = (220, 120, 1080, 1648)
        base = base.crop(crop_box).resize((1080, 1920), Image.Resampling.LANCZOS)

    overlay = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    # Subtle top & bottom atmospheric gradient scrims so typography always reads crisply
    for y in range(280):
        alpha = int(145 * (1.0 - y / 280.0))
        draw.line([(0, y), (1080, y)], fill=(6, 6, 12, alpha))
    for y in range(1360, 1920):
        alpha = int(195 * ((y - 1360) / 560.0))
        draw.line([(0, y), (1080, y)], fill=(6, 6, 12, alpha))

    kanit_bold = str((fonts_dir / "Kanit-Bold.ttf").resolve())
    kanit_med = str((fonts_dir / "Kanit-Medium.ttf").resolve())

    wm_font = ImageFont.truetype(kanit_bold, 30)
    _draw_shadow_text(draw, (540, 74), watermark_text, wm_font, fill=(238, 200, 118, 220))

    if cover_title:
        if cover_category:
            cat_font = ImageFont.truetype(kanit_med, 28)
            _draw_shadow_text(draw, (540, 132), cover_category.strip(), cat_font, fill=(248, 204, 124, 240))
        t_font = ImageFont.truetype(kanit_bold, 46)
        for idx, line in enumerate(_wrap_thai_lines(cover_title, t_font, 880)):
            _draw_shadow_text(draw, (540, 178 + idx * 58), line, t_font, fill=(252, 246, 232, 248))

    if beat_headline and not cover_title:
        h_font = ImageFont.truetype(kanit_bold, 38)
        lines = _wrap_thai_lines(beat_headline.strip(), h_font, 940)
        start_y = 1490 - (len(lines) - 1) * 48
        for idx, line in enumerate(lines):
            _draw_shadow_text(draw, (540, start_y + idx * 50), line, h_font, fill=(255, 244, 214, 244))

    if progress_frac is not None:
        pf = max(0.0, min(1.0, progress_frac))
        draw.rounded_rectangle([90, 1618, 990, 1626], radius=4, fill=(255, 255, 255, 65))
        if pf > 0.01:
            draw.rounded_rectangle([90, 1618, 90 + int(900 * pf), 1626], radius=4, fill=(238, 192, 98, 235))

    out = Image.alpha_composite(base, overlay).convert("RGB")
    out_png.parent.mkdir(parents=True, exist_ok=True)
    out.save(out_png, "PNG")
    return out_png
