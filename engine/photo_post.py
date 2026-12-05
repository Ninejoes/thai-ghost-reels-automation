"""Dark Thai Horror Photo Post renderer (1080x1350) and SEO narrative caption builder."""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from PIL import Image, ImageDraw, ImageFont, ImageOps

from engine.ghost_story_generator import GhostStory, infer_ghost_seo_hashtags


def _wrap_thai_by_width(text: str, font: ImageFont.FreeTypeFont, max_width: int, max_lines: int = 3) -> list[str]:
    """Wraps Thai/mixed text accurately to fit pixel width without relying solely on spaces."""
    raw = " ".join((text or "").split())
    if not raw:
        return []
    lines: list[str] = []
    cur = ""
    i = 0
    while i < len(raw):
        ch = raw[i]
        trial = cur + ch
        if font.getlength(trial) <= max_width:
            cur = trial
            i += 1
            continue
        # Prefer breaking at last space if reasonably close
        sp = cur.rfind(" ")
        if sp > len(cur) // 2:
            lines.append(cur[:sp].strip())
            cur = cur[sp + 1 :] + ch
        else:
            lines.append(cur.strip())
            cur = ch
        i += 1
        if len(lines) >= max_lines - 1:
            rem = (cur + raw[i:]).strip()
            while rem and font.getlength(rem + "…") > max_width and len(rem) > 6:
                rem = rem[:-1]
            lines.append((rem + "…") if font.getlength(cur + raw[i:]) > max_width else rem)
            return lines[:max_lines]
    if cur.strip():
        lines.append(cur.strip())
    return lines[:max_lines]


def build_ghost_photo_story_caption(story: GhostStory) -> str:
    """Builds a readable SEO-optimized Thai horror short story caption for Facebook Photo Posts."""
    tags = story.hashtags or infer_ghost_seo_hashtags(story.title, story.category)
    tag_str = " ".join(tags[:8])
    if "#เงาร้อยเรื่อง" not in tag_str:
        tag_str = f"#เงาร้อยเรื่อง {tag_str}".strip()

    narrative_parts: list[str] = []
    for beat in story.beats[:6]:
        script = " ".join((beat.spoken_script or "").split()).strip()
        if script and script not in narrative_parts:
            narrative_parts.append(script)

    story_body = "\n\n".join(narrative_parts[:4])
    if not story_body:
        story_body = story.summary.strip()

    clues_raw = getattr(story, "clues", None) or [
        line for b in story.beats[1:4] for line in (b.highlight_lines or [])[:1]
    ]
    clues_lines = "\n".join(f"• {c}" for c in clues_raw[:3] if str(c).strip())
    clues_block = f"\n\n📌 ปมความเชื่อที่ต้องรู้:\n{clues_lines}" if clues_lines else ""

    return (
        f"🕯️【{story.title.strip()}】\n"
        f"📖 {story.summary.strip()}\n\n"
        f"{story_body}"
        f"{clues_block}\n\n"
        f"💬 อ่านจบแล้วขนลุกไหมครับ? ใครเคยได้ยินหรือเคยเจอเหตุการณ์คล้ายแบบนี้ คอมเมนต์เล่าสู่กันฟังด้านล่างได้เลย\n"
        f"🔔 กดติดตามเพจ เงาร้อยเรื่อง ไว้ฟังและอ่านตำนานผีไทยใหม่ๆ ทุกวัน (โพสต์ 13:00 น. / คลิปยาว 20:30 น.)\n\n"
        f"{tag_str}"
    ).strip()


def render_ghost_photo_card(
    *,
    story: GhostStory,
    scene_image: Path | None,
    fonts_dir: Path,
    output_path: Path,
) -> Path:
    """Renders a 1080x1350 (4:5 portrait) Thai Ghost SEO Story Photo Card."""
    width, height = 1080, 1350
    canvas = Image.new("RGBA", (width, height), (10, 7, 12, 255))

    # Top atmospheric 2D folklore artwork (upper 760px)
    art_h = 760
    if scene_image and scene_image.is_file():
        src = Image.open(scene_image).convert("RGB")
        fitted = ImageOps.fit(src, (width, art_h), method=Image.Resampling.LANCZOS).convert("RGBA")
        canvas.paste(fitted, (0, 0))
    else:
        bg_draw = ImageDraw.Draw(canvas)
        for y in range(art_h):
            r = int(28 * (1 - y / art_h)) + 10
            bg_draw.line([(0, y), (width, y)], fill=(r, 8, 16, 255))

    # Smooth vertical dark gradient overlay so text is razor-sharp
    grad = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    g_draw = ImageDraw.Draw(grad)
    for y in range(height):
        if y < 140:
            alpha = int(150 * (1 - y / 140))
        elif y < 440:
            alpha = 20
        elif y < art_h:
            t = (y - 440) / max(1, art_h - 440)
            alpha = int(20 + 235 * (t ** 1.35))
        else:
            alpha = 255
        g_draw.line([(0, y), (width, y)], fill=(10, 7, 12, min(255, alpha)))
    canvas = Image.alpha_composite(canvas, grad)

    draw = ImageDraw.Draw(canvas)
    kanit_bold = str((fonts_dir / "Kanit-Bold.ttf").resolve())
    kanit_med = str((fonts_dir / "Kanit-Medium.ttf").resolve())
    badge_font = ImageFont.truetype(kanit_bold, 28)
    meta_font = ImageFont.truetype(kanit_med, 24)
    title_font = ImageFont.truetype(kanit_bold, 50)
    sum_font = ImageFont.truetype(kanit_med, 30)
    clue_font = ImageFont.truetype(kanit_med, 27)

    today_th = datetime.now(ZoneInfo("Asia/Bangkok")).strftime("%d/%m/%Y")

    # Top crimson folklore pill + gold brand label (pure Thai/ASCII for crisp Kanit font rendering)
    cat_label = (story.category or "ตำนานผีไทย").strip()
    pill_w = int(badge_font.getlength(cat_label)) + 48
    draw.rounded_rectangle([54, 46, 54 + pill_w, 102], radius=14, fill=(148, 22, 34, 240))
    draw.text((78, 56), cat_label, font=badge_font, fill=(255, 242, 226, 255))

    brand_txt = f"เงาร้อยเรื่อง  •  {today_th}"
    bw = meta_font.getlength(brand_txt)
    draw.text((width - 54 - bw, 60), brand_txt, font=meta_font, fill=(234, 198, 120, 240))

    # Main headline starting across dark lower gradient transition
    y_cursor = 640
    title_lines = _wrap_thai_by_width(story.title.strip(), title_font, width - 108, max_lines=3)
    for line in title_lines:
        draw.text((56, y_cursor + 3), line, font=title_font, fill=(0, 0, 0, 210))
        draw.text((54, y_cursor), line, font=title_font, fill=(248, 212, 124, 255))
        y_cursor += 64

    y_cursor += 12
    sum_lines = _wrap_thai_by_width(story.summary.strip(), sum_font, width - 108, max_lines=3)
    for line in sum_lines:
        draw.text((54, y_cursor), line, font=sum_font, fill=(228, 224, 232, 245))
        y_cursor += 40

    # Mystery clues dark card
    clues_raw = getattr(story, "clues", None) or [
        line for b in story.beats[1:4] for line in (b.highlight_lines or [])[:1]
    ]
    clues = [str(c).strip() for c in clues_raw if str(c).strip()][:3]
    if clues:
        card_top = max(y_cursor + 18, 975)
        card_bot = min(card_top + 250, height - 104)
        draw.rounded_rectangle([54, card_top, width - 54, card_bot], radius=18, fill=(24, 17, 29, 245))
        draw.rectangle([54, card_top + 14, 62, card_bot - 14], fill=(195, 34, 48, 255))
        cy = card_top + 22
        for clue in clues:
            c_lines = _wrap_thai_by_width(f"• {clue}", clue_font, width - 150, max_lines=2)
            for cl in c_lines:
                if cy + 34 < card_bot - 10:
                    draw.text((84, cy), cl, font=clue_font, fill=(245, 240, 235, 245))
                    cy += 36
            cy += 6

    # Footer prompt inviting caption read
    draw.line([(54, height - 86), (width - 54, height - 86)], fill=(120, 90, 65, 110), width=2)
    draw.text(
        (54, height - 66),
        "อ่านเรื่องเล่าเต็มๆ และที่มาความเชื่อโบราณในแคปชั่น >>",
        font=meta_font,
        fill=(242, 198, 118, 250),
    )

    output_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.convert("RGB").save(output_path, "PNG", optimize=True)
    return output_path
