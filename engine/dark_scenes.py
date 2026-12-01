"""Dark Mystery / Thai Ghost Story HTML/SVG scene generator for 1080x1920 vertical Reels."""
from __future__ import annotations

import html
from pathlib import Path

from engine.ghost_story_generator import GhostBeat, GhostStory

THEMES = {
    "crimson": {
        "bg": "radial-gradient(circle at 50% 28%, #2b0b12 0%, #10060a 52%, #050508 100%)",
        "accent": "#ef4444",
        "accent_soft": "rgba(239, 68, 68, 0.22)",
        "glow": "rgba(220, 38, 38, 0.42)",
        "card": "rgba(18, 10, 14, 0.86)",
        "border": "rgba(239, 68, 68, 0.45)",
    },
    "spectral": {
        "bg": "radial-gradient(circle at 50% 28%, #0c2229 0%, #071117 52%, #04060a 100%)",
        "accent": "#2dd4bf",
        "accent_soft": "rgba(45, 212, 191, 0.18)",
        "glow": "rgba(20, 184, 166, 0.36)",
        "card": "rgba(9, 17, 23, 0.86)",
        "border": "rgba(45, 212, 191, 0.42)",
    },
    "ember": {
        "bg": "radial-gradient(circle at 50% 28%, #2a1808 0%, #120b05 54%, #060507 100%)",
        "accent": "#f59e0b",
        "accent_soft": "rgba(245, 158, 11, 0.20)",
        "glow": "rgba(217, 119, 6, 0.38)",
        "card": "rgba(18, 12, 8, 0.86)",
        "border": "rgba(245, 158, 11, 0.42)",
    },
}


def _svg_illustration(icon_name: str, accent: str) -> str:
    """Returns crisp eerie hand-crafted vector scene art for each horror beat."""
    icons = {
        "elevator": f"""<svg viewBox="0 0 260 260" width="260" height="260">
          <rect x="35" y="25" width="190" height="215" rx="14" fill="#0d0e14" stroke="{accent}" stroke-width="5"/>
          <line x1="130" y1="25" x2="130" y2="240" stroke="{accent}" stroke-width="3" opacity="0.65"/>
          <rect x="82" y="42" width="96" height="36" rx="8" fill="#1b090c" stroke="{accent}" stroke-width="3"/>
          <text x="130" y="68" text-anchor="middle" font-size="24" font-weight="bold" fill="{accent}">FL 4</text>
          <path d="M108 165 C108 128, 152 128, 152 165 L158 228 L102 228 Z" fill="#050508" stroke="{accent}" stroke-width="3"/>
          <circle cx="130" cy="116" r="18" fill="#050508" stroke="{accent}" stroke-width="3"/>
          <circle cx="123" cy="115" r="2.6" fill="#fff"/>
          <circle cx="137" cy="115" r="2.6" fill="#fff"/>
        </svg>""",
        "door": f"""<svg viewBox="0 0 260 260" width="260" height="260">
          <rect x="58" y="24" width="144" height="216" rx="8" fill="#0f0d14" stroke="{accent}" stroke-width="5"/>
          <rect x="74" y="42" width="112" height="82" rx="4" fill="#16131f" stroke="{accent}" stroke-width="2.5" opacity="0.8"/>
          <rect x="74" y="138" width="112" height="84" rx="4" fill="#16131f" stroke="{accent}" stroke-width="2.5" opacity="0.8"/>
          <circle cx="130" cy="83" r="10" fill="#040407" stroke="{accent}" stroke-width="3"/>
          <circle cx="130" cy="83" r="3.5" fill="{accent}"/>
          <circle cx="182" cy="136" r="7" fill="{accent}"/>
          <path d="M40 240 L220 240" stroke="{accent}" stroke-width="4" opacity="0.7"/>
        </svg>""",
        "road": f"""<svg viewBox="0 0 260 260" width="260" height="260">
          <path d="M98 240 L122 86 L138 86 L162 240 Z" fill="#10131a" stroke="{accent}" stroke-width="3"/>
          <line x1="130" y1="230" x2="130" y2="100" stroke="{accent}" stroke-width="4" stroke-dasharray="16 14"/>
          <path d="M35 160 Q70 70 105 160" fill="none" stroke="{accent}" stroke-width="3" opacity="0.5"/>
          <path d="M165 158 Q195 64 226 158" fill="none" stroke="{accent}" stroke-width="3" opacity="0.5"/>
          <circle cx="130" cy="64" r="24" fill="#0a0d12" stroke="{accent}" stroke-width="3" opacity="0.9"/>
          <ellipse cx="130" cy="182" rx="14" ry="28" fill="#050608" stroke="{accent}" stroke-width="2.5"/>
        </svg>""",
        "mirror": f"""<svg viewBox="0 0 260 260" width="260" height="260">
          <ellipse cx="130" cy="130" rx="74" ry="104" fill="#0a1116" stroke="{accent}" stroke-width="6"/>
          <ellipse cx="130" cy="130" rx="60" ry="88" fill="#060b0e" stroke="{accent}" stroke-width="2" opacity="0.6"/>
          <path d="M98 62 L134 114 L118 148 L158 196" fill="none" stroke="#ffffff" stroke-width="2.5" opacity="0.7"/>
          <circle cx="142" cy="116" r="18" fill="#040507" stroke="{accent}" stroke-width="3"/>
          <path d="M114 190 C114 146, 170 146, 170 190" fill="#040507" stroke="{accent}" stroke-width="3"/>
        </svg>""",
        "clock": f"""<svg viewBox="0 0 260 260" width="260" height="260">
          <circle cx="130" cy="130" r="94" fill="#0b0c12" stroke="{accent}" stroke-width="6"/>
          <circle cx="130" cy="130" r="78" fill="none" stroke="{accent}" stroke-width="2" stroke-dasharray="4 10" opacity="0.7"/>
          <line x1="130" y1="130" x2="130" y2="68" stroke="#ffffff" stroke-width="5" stroke-linecap="round"/>
          <line x1="130" y1="130" x2="178" y2="130" stroke="{accent}" stroke-width="6" stroke-linecap="round"/>
          <circle cx="130" cy="130" r="8" fill="{accent}"/>
          <text x="130" y="206" text-anchor="middle" font-size="22" font-weight="bold" fill="{accent}">03:00</text>
        </svg>""",
        "candle": f"""<svg viewBox="0 0 260 260" width="260" height="260">
          <ellipse cx="130" cy="76" rx="46" ry="56" fill="{accent}" opacity="0.16"/>
          <path d="M130 34 C146 58, 146 80, 130 90 C114 80, 114 58, 130 34 Z" fill="{accent}"/>
          <path d="M130 52 C138 66, 138 78, 130 85 C122 78, 122 66, 130 52 Z" fill="#fff7ed"/>
          <rect x="104" y="96" width="52" height="120" rx="8" fill="#e5e0d5" stroke="{accent}" stroke-width="3"/>
          <path d="M104 114 Q118 134 128 116 Q138 142 156 116" fill="#d4cdc0"/>
          <rect x="84" y="216" width="92" height="16" rx="8" fill="{accent}" opacity="0.8"/>
        </svg>""",
        "hotel": f"""<svg viewBox="0 0 260 260" width="260" height="260">
          <rect x="52" y="34" width="156" height="198" rx="8" fill="#0b0c12" stroke="{accent}" stroke-width="5"/>
          <rect x="74" y="58" width="28" height="32" fill="#181218" stroke="{accent}" stroke-width="2"/>
          <rect x="116" y="58" width="28" height="32" fill="#181218" stroke="{accent}" stroke-width="2"/>
          <rect x="158" y="58" width="28" height="32" fill="{accent}" opacity="0.85"/>
          <rect x="74" y="108" width="28" height="32" fill="#181218" stroke="{accent}" stroke-width="2"/>
          <rect x="116" y="108" width="28" height="32" fill="#181218" stroke="{accent}" stroke-width="2"/>
          <rect x="158" y="108" width="28" height="32" fill="#181218" stroke="{accent}" stroke-width="2"/>
          <rect x="106" y="172" width="48" height="60" fill="#050508" stroke="{accent}" stroke-width="3"/>
        </svg>""",
    }
    default_shadow = f"""<svg viewBox="0 0 260 260" width="260" height="260">
      <circle cx="130" cy="130" r="102" fill="{accent}" opacity="0.12"/>
      <circle cx="130" cy="86" r="34" fill="#040507" stroke="{accent}" stroke-width="4"/>
      <path d="M72 228 C72 154, 188 154, 188 228 Z" fill="#040507" stroke="{accent}" stroke-width="4"/>
      <circle cx="117" cy="84" r="4" fill="#ffffff"/>
      <circle cx="143" cy="84" r="4" fill="#ffffff"/>
    </svg>"""
    return icons.get(icon_name, default_shadow)


def _base_shell(theme_name: str, inner_html: str, subtitle_text: str, fonts_dir: Path) -> str:
    theme = THEMES.get(theme_name, THEMES["crimson"])
    kanit_bold = (fonts_dir / "Kanit-Bold.ttf").resolve()
    kanit_med = (fonts_dir / "Kanit-Medium.ttf").resolve()
    sriracha = (fonts_dir / "Sriracha-Regular.ttf").resolve()
    sub_escaped = html.escape(subtitle_text)

    return f"""<!doctype html><html><head><meta charset="utf-8"><style>
@font-face {{ font-family: "Kanit"; src: url("file://{kanit_bold}"); font-weight: 700; }}
@font-face {{ font-family: "KanitMed"; src: url("file://{kanit_med}"); font-weight: 500; }}
@font-face {{ font-family: "HorrorScript"; src: url("file://{sriracha}"); font-weight: 400; }}
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
body {{
  width: 1080px; height: 1920px; overflow: hidden;
  background: {theme["bg"]};
  color: #f8fafc;
  font-family: "Kanit", sans-serif;
  position: relative;
}}
.vignette {{
  position: absolute; inset: 0;
  background: radial-gradient(circle at 50% 45%, transparent 38%, rgba(0,0,0,0.78) 100%);
  pointer-events: none;
}}
.mist {{
  position: absolute; inset: 0;
  background-image:
    radial-gradient(circle at 20% 25%, {theme["accent_soft"]} 0%, transparent 45%),
    radial-gradient(circle at 80% 72%, {theme["accent_soft"]} 0%, transparent 42%);
}}
.top-bar {{
  position: absolute; top: 122px; left: 72px; right: 72px;
  display: flex; align-items: center; justify-content: space-between;
  z-index: 5;
}}
.brand {{
  font-family: "KanitMed", sans-serif; font-size: 30px;
  color: rgba(248, 250, 252, 0.78); letter-spacing: 0.5px;
}}
.badge {{
  padding: 10px 26px; border-radius: 999px;
  background: {theme["accent"]}; color: #050508;
  font-size: 28px; font-weight: 700;
  box-shadow: 0 0 28px {theme["glow"]};
}}
.stage {{
  position: absolute; top: 230px; left: 72px; right: 72px; bottom: 440px;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  gap: 38px; z-index: 4; text-align: center;
}}
.headline {{
  font-size: 62px; line-height: 1.18; font-weight: 700;
  color: #ffffff;
  text-shadow: 0 8px 28px rgba(0,0,0,0.85), 0 0 24px {theme["glow"]};
}}
.art-box {{
  width: 340px; height: 340px; border-radius: 44px;
  background: {theme["card"]};
  border: 3px solid {theme["border"]};
  display: flex; align-items: center; justify-content: center;
  box-shadow: 0 24px 64px rgba(0,0,0,0.75), 0 0 42px {theme["glow"]};
}}
.cards {{
  width: 100%; display: flex; flex-direction: column; gap: 20px;
}}
.card {{
  background: {theme["card"]};
  border-left: 8px solid {theme["accent"]};
  border-top: 1px solid {theme["border"]};
  border-right: 1px solid {theme["border"]};
  border-bottom: 1px solid {theme["border"]};
  border-radius: 22px;
  padding: 26px 32px;
  font-family: "KanitMed", sans-serif;
  font-size: 38px; line-height: 1.35; color: #f1f5f9;
  text-align: left;
  box-shadow: 0 14px 36px rgba(0,0,0,0.6);
}}
.subtitle-wrap {{
  position: absolute; left: 68px; right: 68px; bottom: 285px;
  z-index: 6; text-align: center;
}}
.subtitle {{
  display: inline-block;
  background: rgba(5, 5, 10, 0.86);
  border: 2px solid {theme["border"]};
  border-radius: 20px;
  padding: 18px 30px;
  font-family: "KanitMed", sans-serif;
  font-size: 36px; line-height: 1.38; color: #fef2f2;
  box-shadow: 0 10px 30px rgba(0,0,0,0.85);
}}
</style></head><body>
  <div class="mist"></div>
  <div class="vignette"></div>
  {inner_html}
  <div class="subtitle-wrap"><div class="subtitle">{sub_escaped}</div></div>
</body></html>"""


def build_cover_html(story: GhostStory, fonts_dir: Path) -> str:
    """Builds distinct high-contrast Frame-0 cover thumbnail for reels & shorts."""
    theme = THEMES.get(story.theme, THEMES["crimson"])
    hook_beat = story.beats[0]
    art = _svg_illustration(hook_beat.icon_name, theme["accent"])
    inner = f"""
    <div class="top-bar">
      <div class="badge">{html.escape(story.category)}</div>
      <div class="brand">คลังหลอน 1 นาที</div>
    </div>
    <div class="stage">
      <div class="art-box">{art}</div>
      <div class="headline" style="font-size: 68px;">{html.escape(story.title)}</div>
      <div class="cards">
        <div class="card" style="text-align:center; border-left:none; border-top:4px solid {theme['accent']};">
          {html.escape(story.summary)}
        </div>
      </div>
    </div>"""
    return _base_shell(story.theme, inner, "🎧 เปิดเสียง... แล้วฟังเรื่องหลอนคืนนี้ให้จบใน 1 นาที", fonts_dir)


def build_beat_shot_html(
    story: GhostStory,
    beat: GhostBeat,
    subtitle_line: str,
    shot_index: int,
    fonts_dir: Path,
) -> str:
    """Builds atmospheric dark storyboard shot HTML for Chrome rendering."""
    theme = THEMES.get(story.theme, THEMES["crimson"])
    art = _svg_illustration(beat.icon_name, theme["accent"])
    cards_html = "".join(
        f'<div class="card">{html.escape(line)}</div>' for line in beat.highlight_lines[:2]
    )
    cue_html = (
        f'<div style="font-family:KanitMed,sans-serif;font-size:28px;color:{theme["accent"]};opacity:0.9;">'
        f'🕯️ {html.escape(beat.visual_cue)}</div>'
        if beat.visual_cue
        else ""
    )
    scale_hint = "transform: scale(1.03);" if shot_index % 2 == 1 else ""
    inner = f"""
    <div class="top-bar">
      <div class="badge">{html.escape(beat.badge)}</div>
      <div class="brand">คลังหลอน 1 นาที</div>
    </div>
    <div class="stage">
      <div class="headline">{html.escape(beat.headline)}</div>
      <div class="art-box" style="{scale_hint}">{art}</div>
      {cue_html}
      <div class="cards">{cards_html}</div>
    </div>"""
    return _base_shell(story.theme, inner, subtitle_line, fonts_dir)
