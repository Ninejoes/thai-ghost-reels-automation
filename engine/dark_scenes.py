"""Cohesive wide-stage choreography & subtle overlay builder for DODI-style 2D Ghost Reels."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from engine.ghost_story_generator import GhostStory

STAGE_FILES = {
    "minimart": "wide_minimart.jpg",
    "corridor": "wide_corridor.jpg",
    "folklore": "wide_folklore.jpg",
    "road": "wide_road.jpg",
}


@dataclass
class ShotPlan:
    stage_path: Path
    pan_x_start_ratio: float  # 0.0 (left) .. 1.0 (right edge of crop window)
    pan_x_end_ratio: float
    hero_char: Path | None  # Transparent RGBA foreground character
    hero_height: int
    hero_x0: int
    hero_x1: int
    hero_y: int
    ghost_char: Path | None  # Transparent RGBA ghost silhouette
    ghost_height: int
    ghost_x0: int
    ghost_x1: int
    ghost_y: int
    ghost_fade_in: float
    show_cover_title: bool = False
    is_outro: bool = False


def select_story_world_stage(story: GhostStory, stages_dir: Path) -> str:
    """Chooses one cohesive panoramic world matching the entire episode's setting."""
    title_low = f"{story.title} {story.category}".lower()
    text_all = f"{title_low} {story.summary}".lower()
    if any(k in title_low for k in ("ลิฟต์", "หอพัก", "ประตู", "คอนโด", "โรงแรม", "เคาะ")) and (stages_dir / STAGE_FILES["corridor"]).exists():
        return "corridor"
    if any(k in text_all for k in ("มินิมาร์ท", "แคชเชียร์", "ร้านสะดวกซื้อ")) and (stages_dir / STAGE_FILES["minimart"]).exists():
        return "minimart"
    if any(k in title_low for k in ("ถนน", "ขับรถ", "โค้ง", "ข้างทาง")) and (stages_dir / STAGE_FILES["road"]).exists():
        return "road"
    return "folklore" if (stages_dir / STAGE_FILES["folklore"]).exists() else next(iter(STAGE_FILES))


def build_story_shot_plans(story: GhostStory, assets_dir: Path) -> list[ShotPlan]:
    """Creates a cohesive 5-beat camera + character + ghost choreography inside one stage."""
    stages_dir = assets_dir / "stages"
    chars_dir = assets_dir / "characters"
    world = select_story_world_stage(story, stages_dir)
    stage_path = stages_dir / STAGE_FILES[world]

    clerk_l = chars_dir / "char_clerk.png"
    clerk_r = chars_dir / "char_clerk_flip.png"
    ghost_img = chars_dir / "char_ghost_indigo.png"

    hero_l = clerk_l if clerk_l.exists() else None
    hero_r = clerk_r if clerk_r.exists() else hero_l
    ghost = ghost_img if ghost_img.exists() else None

    # Wide 16:9 stages (minimart, corridor) span 3414px -> dramatic left/center/right panning;
    # Blended stages span 1900px -> smooth lateral pan across 820px.
    if world == "minimart":
        return [
            # Beat 1 (hook): Open on aisle floor near beverage fridges, clerk glides along tiled aisle
            ShotPlan(stage_path, 0.05, 0.42, hero_l, 960, 120, 230, 810, None, 0, 0, 0, 0, 0.0, show_cover_title=True),
            # Beat 2 (setup): Sweep right across snack aisle toward counter/lamp; clerk walks near aisle edge
            ShotPlan(stage_path, 0.45, 0.78, hero_r, 940, 260, 200, 820, None, 0, 0, 0, 0, 0.0),
            # Beat 3 (warning): Dark middle aisle where indigo ghost slowly emerges & drifts closer
            ShotPlan(stage_path, 0.56, 0.34, None, 0, 0, 0, 0, ghost, 760, 380, 340, 640, 1.0),
            # Beat 4 (twist): Pan toward CCTV & register while ghost looms behind clerk's shoulder
            ShotPlan(stage_path, 0.90, 0.76, hero_l, 980, 460, 430, 820, ghost, 1020, 150, 290, 740, 0.6),
            # Beat 5 (outro): Slow moody pan back to empty cold aisle
            ShotPlan(stage_path, 0.48, 0.12, None, 0, 0, 0, 0, ghost, 640, 410, 430, 720, 0.3, is_outro=True),
        ]
    if world == "corridor":
        return [
            # Beat 1 (hook): Pan from red elevator -> corridor, resident approaching
            ShotPlan(stage_path, 0.04, 0.38, hero_r, 980, 140, 260, 820, None, 0, 0, 0, 0, 0.0, show_cover_title=True),
            # Beat 2 (setup): Pan to apartment door on right
            ShotPlan(stage_path, 0.55, 0.92, hero_l, 980, 590, 520, 820, None, 0, 0, 0, 0, 0.0),
            # Beat 3 (warning): Elevator doors / deep corridor with ghost fading in & drifting closer
            ShotPlan(stage_path, 0.12, 0.32, None, 0, 0, 0, 0, ghost, 820, 340, 310, 650, 1.2),
            # Beat 4 (twist): Close beside door/hallway as ghost creeps behind character
            ShotPlan(stage_path, 0.86, 0.72, hero_l, 1020, 560, 520, 790, ghost, 1060, 150, 310, 730, 0.8),
            # Beat 5 (outro): Slow pan back across haunted corridor
            ShotPlan(stage_path, 0.55, 0.15, None, 0, 0, 0, 0, None, 0, 0, 0, 0, 0.0, is_outro=True),
        ]

    # Folklore / Road blended panoramas (1900px wide -> full smooth sweep left<->right)
    return [
        ShotPlan(stage_path, 0.02, 0.48, hero_r, 920, 140, 240, 860, None, 0, 0, 0, 0, 0.0, show_cover_title=True),
        ShotPlan(stage_path, 0.48, 0.95, hero_l, 940, 590, 530, 850, None, 0, 0, 0, 0, 0.0),
        ShotPlan(stage_path, 0.90, 0.50, None, 0, 0, 0, 0, ghost, 820, 360, 320, 660, 1.2),
        ShotPlan(stage_path, 0.65, 0.25, hero_l, 980, 560, 530, 810, ghost, 1020, 170, 320, 750, 0.8),
        ShotPlan(stage_path, 0.20, 0.80, None, 0, 0, 0, 0, None, 0, 0, 0, 0, 0.0, is_outro=True),
    ]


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


def build_brand_hud_overlay(
    out_png: Path,
    fonts_dir: Path,
    watermark_text: str = "คลังหลอน",
    cover_title: str | None = None,
    cover_category: str | None = None,
    outro_hint: bool = False,
) -> Path:
    """Creates a 1080x1920 transparent RGBA HUD overlay (top gold watermark / clean title)."""
    overlay = Image.new("RGBA", (1080, 1920), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    kanit_bold = str((fonts_dir / "Kanit-Bold.ttf").resolve())
    kanit_med = str((fonts_dir / "Kanit-Medium.ttf").resolve())

    # Subtle top-center gold watermark matching DODI placement
    wm_font = ImageFont.truetype(kanit_bold, 30)
    _draw_shadow_text(draw, (540, 78), watermark_text, wm_font, fill=(224, 190, 112, 200))

    if cover_title:
        if cover_category:
            cat_font = ImageFont.truetype(kanit_med, 28)
            _draw_shadow_text(draw, (540, 138), cover_category.strip(), cat_font, fill=(245, 198, 120, 235))
        t_font = ImageFont.truetype(kanit_bold, 48)
        for idx, line in enumerate(_wrap_thai_lines(cover_title, t_font, 880)):
            _draw_shadow_text(draw, (540, 184 + idx * 60), line, t_font, fill=(252, 246, 232, 242))

    if outro_hint:
        cta_font = ImageFont.truetype(kanit_med, 30)
        _draw_shadow_text(
            draw,
            (540, 1480),
            "กดติดตามไว้ ฟังเรื่องหลอนใหม่ทุกคืน",
            cta_font,
            fill=(245, 224, 170, 215),
        )

    out_png.parent.mkdir(parents=True, exist_ok=True)
    overlay.save(out_png, "PNG")
    return out_png
