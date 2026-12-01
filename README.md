# Thai Ghost Reels Automation (คลังหลอน 1 นาที)

Automated 9:16 vertical Thai ghost-story video generator & multi-platform publisher (**Facebook Reels**, **YouTube Shorts**, **TikTok**, and **Telegram copy-caption alerts**), built as an isolated Git repository with its own dedicated YouTube Data API quota, scheduler, and dark atmospheric visual/audio engine.

## Features
- **Dedicated Dark Horror Engine:** Midnight atmospheric scenes, custom SVG horror illustrations, flickering glow, distinct Frame-0 episode covers, bottom safe-zone Thai subtitles (`1080x1920`, 30fps `H.264 + AAC`).
- **3 Rotating Story Formats:**
  1. `rules_of_horror` — กฎสยองขวัญชวนขนลุก
  2. `thai_legend` — ตำนานผีไทย & สถานที่อาถรรพ์
  3. `midnight_twist` — เรื่องหลอนสั้นหักมุมก่อนนอน
- **Free Unlimited Storyteller Audio:** Deep Thai voice narration (`edge-tts` `th-TH-NiwatNeural`) + procedural dark suspense ambient music.
- **Isolated Quotas & Channels:** Dedicated GitHub Actions 24/7 Cloud Scheduler (`19:45`, `21:30`, `23:00` ICT) with independent secrets (`FB_PAGE_ID`, `FB_PAGE_TOKEN`, `YT_CLIENT_ID`, `YT_CLIENT_SECRET`, `YT_REFRESH_TOKEN`, `TIKTOK_*`, `TELEGRAM_*`).

## Quick Local Render
```bash
python -m venv .venv
.venv/bin/pip install -r requirements.txt
python main.py --output outputs/ghost-preview.mp4
python main.py --topic "กฎ 4 ข้อของลิฟต์ตัวสุดท้ายหลังเที่ยงคืน" --output outputs/custom.mp4
```
