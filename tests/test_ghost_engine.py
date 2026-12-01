"""Unit tests for Thai Ghost Reels wide stage choreography, overlays, and publishers."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.dark_scenes import build_brand_hud_overlay, build_story_shot_plans
from engine.ghost_story_generator import select_ghost_story
from engine.publishers import build_youtube_ghost_metadata, publish_all_channels


class GhostEngineTests(unittest.TestCase):
    def test_wide_stage_choreography_and_hud_overlay(self) -> None:
        story = select_ghost_story()
        self.assertGreaterEqual(len(story.beats), 4)
        self.assertIn("#เรื่องผี", story.caption)

        repo_root = Path(__file__).resolve().parent.parent
        plans = build_story_shot_plans(story, repo_root / "assets")
        self.assertEqual(len(plans), len(story.beats))
        self.assertTrue(all(p.stage_path.exists() for p in plans))
        self.assertTrue(any(p.hero_char and p.hero_char.exists() for p in plans))
        self.assertTrue(any(p.ghost_char and p.ghost_char.exists() for p in plans))

        with tempfile.TemporaryDirectory() as tmp:
            hud_png = Path(tmp) / "hud.png"
            build_brand_hud_overlay(
                hud_png,
                fonts_dir=repo_root / "assets" / "fonts",
                cover_title=story.title,
                cover_category=story.category,
            )
            self.assertTrue(hud_png.exists() and hud_png.stat().st_size > 5_000)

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
