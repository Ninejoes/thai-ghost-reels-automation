#!/usr/bin/env python3
"""CLI entrypoint for Thai Ghost Reels Automation."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from engine.ghost_story_generator import select_ghost_story
from engine.history_store import record_posted_story
from engine.pipeline import run_ghost_photo_post_pipeline, run_ghost_pipeline
from engine.publishers import publish_all_channels


def main() -> None:
    parser = argparse.ArgumentParser(description="Thai Ghost Reels Automation Engine")
    parser.add_argument(
        "--mode",
        choices=["reel", "photo-post"],
        default="reel",
        help="Output mode: 'reel' (1080x1920 video) or 'photo-post' (1080x1350 Facebook story image)",
    )
    parser.add_argument("--topic", type=str, default=None, help="Optional ghost story topic prompt")
    parser.add_argument("--output", "-o", type=Path, default=None, help="Target output MP4/PNG path")
    parser.add_argument("--publish", action="store_true", help="Publish to configured social channels")
    parser.add_argument("--publish-prebuilt", type=Path, default=None, help="Publish pre-rendered MP4 directly")
    args = parser.parse_args()

    if args.publish_prebuilt:
        story = select_ghost_story(topic_prompt=args.topic.strip() if args.topic else None, use_seo=False)
        res_map = publish_all_channels(args.publish_prebuilt, story)
        if any(str(v).startswith("http") or str(v).startswith("v_inbox") for v in res_map.values()):
            record_posted_story(
                title=story.title,
                category=story.category,
                legend_key=str((story.metadata or {}).get("legend_key", "")),
                source="prebuilt_publish",
                results=res_map,
            )
        print("=" * 60)
        print("[THAI GHOST PREBUILT PUBLISH COMPLETE]")
        print(f"Title: {story.title} ({story.category})")
        print(f"Facebook: {res_map['facebook']}")
        print(f"YouTube:  {res_map['youtube']}")
        print(f"TikTok:   {res_map['tiktok']}")
        print("=" * 60)
        return

    if args.mode == "photo-post":
        res = run_ghost_photo_post_pipeline(
            topic_prompt=args.topic.strip() if args.topic else None,
            output_path=args.output,
            publish=args.publish,
        )
        print("=" * 60)
        print("[THAI GHOST PHOTO POST COMPLETE]")
        print(f"Title: {res['title']} ({res['category']})")
        print(f"File: {res['image_path']} ({int(res['image_size']):,} bytes)")
        print(f"Facebook: {res['facebook']}")
        print("=" * 60)
        return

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
