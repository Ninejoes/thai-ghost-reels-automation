"""Unit tests for Thai folklore ghost legends, still scenes, and publishers."""
from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from engine.dark_scenes import compose_still_scene_frame, resolve_cohesive_still_scenes
from engine.ghost_story_generator import select_ghost_story
from engine.publishers import build_youtube_ghost_metadata, publish_all_channels


class GhostEngineTests(unittest.TestCase):
    def test_folklore_story_and_still_scenes(self) -> None:
        story = select_ghost_story(topic_prompt="ผีกระสือ")
        self.assertIn("กระสือ", story.title)
        self.assertIn("#ผีกระสือ", story.caption)

        repo_root = Path(__file__).resolve().parent.parent
        paths = resolve_cohesive_still_scenes(story, repo_root / "assets" / "scenes")
        self.assertEqual(len(paths), len(story.beats))
        for p in paths:
            self.assertTrue(p.exists())

        with tempfile.TemporaryDirectory() as tmp:
            out_png = Path(tmp) / "cover.png"
            compose_still_scene_frame(
                paths[0],
                out_png,
                fonts_dir=repo_root / "assets" / "fonts",
                cover_title=story.title,
                cover_category=story.category,
            )
            self.assertTrue(out_png.exists() and out_png.stat().st_size > 10_000)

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
