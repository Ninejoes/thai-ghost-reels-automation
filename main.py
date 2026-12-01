#!/usr/bin/env python3
"""CLI entrypoint for Thai Ghost Reels Automation."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from engine.pipeline import run_ghost_pipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="Thai Ghost Reels Automation Engine")
    parser.add_argument("--topic", type=str, default=None, help="Optional ghost story topic prompt")
    parser.add_argument("--output", "-o", type=Path, default=None, help="Target output MP4 path")
    parser.add_argument("--publish", action="store_true", help="Publish to configured social channels")
    args = parser.parse_args()

    res = run_ghost_pipeline(
        topic_prompt=args.topic.strip() if args.topic else None,
        output_path=args.output,
        publish=args.publish,
    )
    print("=" * 60)
    print("[THAI GHOST REEL COMPLETE]")
    print(f"Title: {res['title']} ({res['category']})")
    print(f"File: {res['video_path']} ({int(res['video_size']):,} bytes, {res['duration']})")
    print(f"Facebook: {res['facebook']}")
    print(f"YouTube:  {res['youtube']}")
    print(f"TikTok:   {res['tiktok']}")
    print("=" * 60)


if __name__ == "__main__":
    main()
