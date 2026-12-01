"""Unit tests for Thai folklore ghost legends, Cloudflare AI illustrator, and publishers."""
from __future__ import annotations

import base64
import io
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

from PIL import Image

from engine.ai_illustrator import STYLE_PREFIX, generate_story_beat_images
from engine.dark_scenes import compose_still_scene_frame, resolve_cohesive_still_scenes
from engine.ghost_seo_researcher import fetch_trending_ghost_topics
from engine.ghost_story_generator import select_ghost_story
from engine.publishers import build_youtube_ghost_metadata, publish_all_channels


def _fake_png_b64() -> str:
    buf = io.BytesIO()
    Image.new("RGB", (64, 64), (200, 120, 60)).save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


class GhostEngineTests(unittest.TestCase):
    def test_folklore_story_has_custom_visual_prompts(self) -> None:
        story = select_ghost_story(topic_prompt="ผีกระสือ")
        self.assertIn("กระสือ", story.title)
        self.assertTrue(all(b.visual_prompt for b in story.beats))
        self.assertIn("clothesline", story.beats[0].visual_prompt.lower())

        repo_root = Path(__file__).resolve().parent.parent
        paths = resolve_cohesive_still_scenes(story, repo_root / "assets" / "scenes")
        self.assertEqual(len(paths), len(story.beats))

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

    def test_ai_illustrator_generates_per_beat_with_cloudflare(self) -> None:
        story = select_ghost_story(topic_prompt="ผีกระสือ")
        fake_resp = MagicMock(ok=True, status_code=200, headers={"content-type": "application/json"})
        fake_resp.json.return_value = {"result": {"image": _fake_png_b64()}}

        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch.dict(os.environ, {"CF_ACCOUNT_ID": "acc1", "CF_API_TOKEN": "tok1"}, clear=True),
                patch("engine.ai_illustrator.requests.post", return_value=fake_resp) as mock_post,
            ):
                imgs = generate_story_beat_images(story, Path(tmp))
            self.assertIsNotNone(imgs)
            self.assertEqual(len(imgs), len(story.beats))
            self.assertEqual(mock_post.call_count, len(story.beats))
            for p in imgs:
                self.assertTrue(p.exists())

    def test_youtube_metadata_limits(self) -> None:
        story = select_ghost_story()
        meta = build_youtube_ghost_metadata(story)
        self.assertLessEqual(len(meta["snippet"]["title"]), 100)
        self.assertIn("#Shorts", meta["snippet"]["description"])
        self.assertEqual(meta["snippet"]["categoryId"], "24")

    def test_seo_and_thai_cartoon_storyboard(self) -> None:
        self.assertNotIn("anime", STYLE_PREFIX.lower())
        self.assertNotIn("ghibli", STYLE_PREFIX.lower())
        self.assertIn("thai", STYLE_PREFIX.lower())

        story = select_ghost_story(topic_prompt="พิธีผ่าจ้าน")
        self.assertIn("ผ่าจ้าน", story.title)
        self.assertEqual(len(story.beats), 8)
        self.assertTrue(all(b.visual_prompt for b in story.beats))

        with patch("engine.ghost_seo_researcher.requests.get", side_effect=OSError("offline")):
            trends = fetch_trending_ghost_topics(limit=5)
        self.assertGreaterEqual(len(trends), 3)
        self.assertEqual(trends[0]["matched_keyword"], "ผ่าจ้าน")

    def test_publish_skips_cleanly_without_secrets(self) -> None:
        story = select_ghost_story()
        with patch.dict(os.environ, {}, clear=True):
            res = publish_all_channels(Path("/tmp/none.mp4"), story)
        self.assertEqual(res, {"facebook": "skipped", "youtube": "skipped", "tiktok": "skipped"})


if __name__ == "__main__":
    unittest.main()
