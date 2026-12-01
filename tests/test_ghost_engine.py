"""Unit tests for Thai Ghost Reels story generator, scene HTML, and publishers."""
from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.dark_scenes import build_beat_shot_html, build_cover_html
from engine.ghost_story_generator import select_ghost_story
from engine.publishers import build_youtube_ghost_metadata, publish_all_channels


class GhostEngineTests(unittest.TestCase):
    def test_select_curated_ghost_story_and_scenes(self) -> None:
        story = select_ghost_story()
        self.assertGreaterEqual(len(story.beats), 4)
        self.assertIn("#เรื่องผี", story.caption)
        fonts_dir = Path(__file__).resolve().parent.parent / "assets" / "fonts"
        cover = build_cover_html(story, fonts_dir)
        self.assertIn(story.title, cover)
        shot = build_beat_shot_html(story, story.beats[1], "ทดสอบซับไตเติล", 0, fonts_dir)
        self.assertIn("ทดสอบซับไตเติล", shot)

    def test_youtube_metadata_limits(self) -> None:
        story = select_ghost_story()
        meta = build_youtube_ghost_metadata(story)
        self.assertLessEqual(len(meta["snippet"]["title"]), 100)
        self.assertIn("#Shorts", meta["snippet"]["description"])
        self.assertEqual(meta["snippet"]["categoryId"], "24")

    def test_publish_skips_cleanly_without_secrets(self) -> None:
        story = select_ghost_story()
        with patch.dict(os.environ, {}, clear=True):
            res = publish_all_channels(Path("/tmp/none.mp4"), story)
        self.assertEqual(res, {"facebook": "skipped", "youtube": "skipped", "tiktok": "skipped"})


if __name__ == "__main__":
    unittest.main()
