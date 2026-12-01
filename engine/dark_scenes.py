"""Full-bleed 9:16 2D folklore illustration compositor matching DODI-style matte Reels."""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from engine.ghost_story_generator import GhostBeat, GhostStory

SCENE_FILES = {
    "stilt_house": "stilt_house.jpg",
    "banyan_shrine": "banyan_shrine.jpg",
    "lonely_road": "lonely_road.jpg",
    "dorm_hallway": "dorm_hallway.jpg",
    "old_elevator": "old_elevator.jpg",
    "antique_mirror": "antique_mirror.jpg",
    "minimart": "minimart_night.jpg",
    "lantern_walker": "lantern_walker.jpg",
}

ICON_TO_SCENE = {
    "elevator": "old_elevator",
    "door": "dorm_hallway",
    "hotel": "dorm_hallway",
    "road": "lonely_road",
    "mirror": "antique_mirror",
    "candle": "banyan_shrine",
    "clock": "stilt_house",
    "shadow": "lantern_walker",
    "minimart": "minimart",
}


def resolve_story_scene_sequence(story: GhostStory, scenes_dir: Path) -> list[Path]:
    """Selects distinct, story-matched 1080x1920 illustrated plates across all beats."""
    text_all = f"{story.title} {story.summary}".lower()
    available = [k for k, fn in SCENE_FILES.items() if (scenes_dir / fn).exists()]
    if not available:
        raise FileNotFoundError(f"No 2D scene plates found in {scenes_dir}")

    # Contextual hero opening plate for Frame 0 / thumbnail
    if any(k in text_all for k in ("มินิมาร์ท", "กะดึก", "ร้าน")):
        hero = "minimart"
    elif "ลิฟต์" in text_all:
        hero = "old_elevator"
    elif "กระจก" in text_all:
        hero = "antique_mirror"
    elif any(k in text_all for k in ("ถนน", "ขับรถ", "โค้ง")):
        hero = "lonely_road"
    elif any(k in text_all for k in ("ศาล", "ต้นโพธิ์", "บนบาน")):
        hero = "banyan_shrine"
    elif any(k in text_all for k in ("หอ", "ประตู", "เคาะ")):
        hero = "dorm_hallway"
    else:
        hero = "stilt_house"

    chosen_keys: list[str] = []
    for idx, beat in enumerate(story.beats):
        cand = hero if idx == 0 else ICON_TO_SCENE.get(beat.icon_name, "lantern_walker")
        if cand not in available or cand in chosen_keys:
            # Pick a complementary scene not yet used in this episode
            fallback_order = [
                "lantern_walker",
                "stilt_house",
                "dorm_hallway",
                "banyan_shrine",
                "antique_mirror",
                "lonely_road",
                "old_elevator",
                "minimart",
            ]
            cand = next((k for k in fallback_order if k in available and k not in chosen_keys), available[idx % len(available)])
        chosen_keys.append(cand)

    return [scenes_dir / SCENE_FILES[k] for k in chosen_keys]


def _draw_text_with_soft_shadow(
    draw: ImageDraw.ImageDraw,
    pos: tuple[float, float],
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, int, int, int],
    anchor: str = "ma",
) -> None:
    x, y = pos
    for dx, dy in ((0, 3), (2, 2), (-2, 2), (0, -1)):
        draw.text((x + dx, y + dy), text, font=font, fill=(0, 0, 0, 175), anchor=anchor)
    draw.text((x, y), text, font=font, fill=fill, anchor=anchor)


def _wrap_thai_lines(text: str, font: ImageFont.FreeTypeFont, max_width: int) -> list[str]:
    words = text.strip().split(" ")
    if len(words) <= 1 and len(text) > 22:
        mid = len(text) // 2
        return [text[:mid].strip(), text[mid:].strip()]
    lines: list[str] = []
    current = ""
    for w in words:
        trial = f"{current} {w}".strip()
        if font.getlength(trial) <= max_width:
            current = trial
        else:
            if current:
                lines.append(current)
            current = w
    if current:
        lines.append(current)
    return lines[:2]


def prepare_composited_plate(
    scene_path: Path,
    out_path: Path,
    fonts_dir: Path,
    watermark_text: str = "คลังหลอน",
    cover_title: str | None = None,
    cover_category: str | None = None,
) -> Path:
    """Composites subtle watermark and optional top-sky cover title without obscuring artwork."""
    base = Image.open(scene_path).convert("RGBA")
    if base.size != (1080, 1920):
        base = base.resize((1080, 1920), Image.Resampling.LANCZOS)

    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    kanit_bold = str((fonts_dir / "Kanit-Bold.ttf").resolve())
    kanit_med = str((fonts_dir / "Kanit-Medium.ttf").resolve())

    # Understated top-center muted-gold watermark (DODI-style placement at ~4.5% height)
    wm_font = ImageFont.truetype(kanit_bold, 30)
    _draw_text_with_soft_shadow(
        draw,
        (540, 82),
        watermark_text,
        wm_font,
        fill=(224, 190, 112, 195),
        anchor="ma",
    )

    # Subtle top-sky episode title ONLY on Frame-0 / opening shot for distinct channel thumbnails
    if cover_title:
        if cover_category:
            cat_font = ImageFont.truetype(kanit_med, 28)
            _draw_text_with_soft_shadow(
                draw,
                (540, 146),
                cover_category.strip(),
                cat_font,
                fill=(245, 198, 120, 230),
                anchor="ma",
            )
        title_font = ImageFont.truetype(kanit_bold, 50)
        lines = _wrap_thai_lines(cover_title, title_font, max_width=880)
        y_start = 192
        for idx, line in enumerate(lines):
            _draw_text_with_soft_shadow(
                draw,
                (540, y_start + idx * 64),
                line,
                title_font,
                fill=(252, 246, 232, 240),
                anchor="ma",
            )

    composited = Image.alpha_composite(base, overlay).convert("RGB")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    composited.save(out_path, "PNG")
    return out_path
