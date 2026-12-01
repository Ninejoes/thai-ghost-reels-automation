"""Cohesive still-scene storyboard selector & minimal DODI-style HUD overlay."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from engine.ghost_story_generator import GhostStory

WORLD_SCENE_SEQUENCES: dict[str, list[str]] = {
    "minimart": [
        "minimart_coolers.jpg",
        "minimart_counter.jpg",
        "minimart_aisle.jpg",
        "minimart_night.jpg",
        "minimart_cctv_closeup.jpg",
    ],
    "elevator": [
        "corridor_elevator.jpg",
        "corridor_middle.jpg",
        "old_elevator.jpg",
        "antique_mirror.jpg",
        "corridor_door_ajar.jpg",
    ],
    "dorm": [
        "dorm_hallway.jpg",
        "corridor_middle.jpg",
        "corridor_door_ajar.jpg",
        "antique_mirror.jpg",
        "corridor_elevator.jpg",
    ],
    "road": [
        "lonely_road.jpg",
        "lantern_walker.jpg",
        "river_pagoda_dusk.jpg",
        "antique_mirror.jpg",
        "banyan_shrine.jpg",
    ],
    "mirror": [
        "antique_mirror.jpg",
        "corridor_door_ajar.jpg",
        "stilt_house_lantern.jpg",
        "antique_mirror.jpg",
        "lantern_walker.jpg",
    ],
    "shrine": [
        "river_pagoda_dusk.jpg",
        "banyan_shrine_dusk.jpg",
        "stilt_house_lantern.jpg",
        "banyan_shrine.jpg",
        "lantern_walker.jpg",
    ],
}


def resolve_cohesive_still_scenes(story: GhostStory, scenes_dir: Path) -> list[Path]:
    """Maps each of the 5 story beats to a cohesive still 1080x1920 illustration."""
    title_low = f"{story.title} {story.category}".lower()
    if any(k in title_low for k in ("มินิมาร์ท", "กะดึก", "แคชเชียร์")):
        world = "minimart"
    elif "ลิฟต์" in title_low:
        world = "elevator"
    elif any(k in title_low for k in ("หอพัก", "ประตู", "เคาะ")):
        world = "dorm"
    elif any(k in title_low for k in ("ถนน", "ขับรถ", "โค้ง", "ข้างทาง")):
        world = "road"
    elif "กระจก" in title_low:
        world = "mirror"
    else:
        world = "shrine"

    candidates = WORLD_SCENE_SEQUENCES[world]
    fallback = scenes_dir / "stilt_house.jpg"
    paths: list[Path] = []
    for idx in range(len(story.beats)):
        fn = candidates[idx % len(candidates)]
        p = scenes_dir / fn
        paths.append(p if p.exists() else fallback)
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
    words = text.strip().split(" ")
    if len(words) <= 1 and len(text) > 22:
        mid = len(text) // 2
        return [text[:mid].strip(), text[mid:].strip()]
    lines: list[str] = []
    cur = ""
    for w in words:
        trial = f"{cur} {w}".strip()
        if font.getlength(trial) <= max_width:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines[:2]


def compose_still_scene_frame(
    scene_path: Path,
    out_png: Path,
    fonts_dir: Path,
    watermark_text: str = "คลังหลอน",
    cover_title: str | None = None,
    cover_category: str | None = None,
) -> Path:
    """Composites minimal DODI-style gold top watermark (and opening title) over pure still art."""
    base = Image.open(scene_path).convert("RGBA")
    if base.size != (1080, 1920):
        base = base.resize((1080, 1920), Image.Resampling.LANCZOS)

    overlay = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    kanit_bold = str((fonts_dir / "Kanit-Bold.ttf").resolve())
    kanit_med = str((fonts_dir / "Kanit-Medium.ttf").resolve())

    wm_font = ImageFont.truetype(kanit_bold, 30)
    _draw_shadow_text(draw, (540, 78), watermark_text, wm_font, fill=(224, 190, 112, 200))

    if cover_title:
        if cover_category:
            cat_font = ImageFont.truetype(kanit_med, 28)
            _draw_shadow_text(draw, (540, 138), cover_category.strip(), cat_font, fill=(245, 198, 120, 235))
        t_font = ImageFont.truetype(kanit_bold, 48)
        for idx, line in enumerate(_wrap_thai_lines(cover_title, t_font, 880)):
            _draw_shadow_text(draw, (540, 184 + idx * 60), line, t_font, fill=(252, 246, 232, 242))

    out = Image.alpha_composite(base, overlay).convert("RGB")
    out_png.parent.mkdir(parents=True, exist_ok=True)
    out.save(out_png, "PNG")
    return out_png
