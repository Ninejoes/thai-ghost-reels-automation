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
from engine.ghost_seo_researcher import fetch_trending_ghost_topics, pick_seo_ghost_topic
from engine.ghost_story_generator import select_ghost_story, select_seo_ghost_story_for_photo_post
from engine.history_store import is_story_duplicate, record_posted_story
from engine.pipeline import run_ghost_photo_post_pipeline
from engine.publishers import build_youtube_ghost_metadata, publish_all_channels, publish_facebook_photo_post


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

    def test_history_prevents_duplicate_and_rotates_curated_legends(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            hist = Path(tmp) / "posted_stories.json"
            record_posted_story(
                title="อาคมหมอผี & โหงพราย คืออะไร?",
                category="ความเชื่อโบราณ",
                legend_key="หมอผี",
                history_path=hist,
            )
            self.assertTrue(
                is_story_duplicate(
                    "คำสารภาพของหมอผี ต่อยอดสู่หนังผีร้อยล้าน",
                    history_records=[{"title": "อาคมหมอผี", "legend_key": "หมอผี"}],
                )
            )
            picked_titles: list[str] = []
            with patch.dict(os.environ, {}, clear=True):
                for _ in range(5):
                    st = select_ghost_story(history_path=hist)
                    self.assertNotIn("หมอผี", st.title)
                    self.assertNotIn(st.title, picked_titles)
                    picked_titles.append(st.title)
                    record_posted_story(
                        title=st.title,
                        category=st.category,
                        legend_key=str(st.metadata.get("legend_key", "")),
                        history_path=hist,
                    )
            self.assertEqual(len(set(picked_titles)), 5)

    def test_seo_filters_movie_pr_noise_and_respects_history(self) -> None:
        fake_rss = """<?xml version="1.0" encoding="UTF-8"?>
        <rss><channel>
          <item><title>คำสารภาพของหมอผี ทะลุร้อยล้านใน 5 วัน - News</title></item>
          <item><title>ข้างบ้าน หนังผีไทย เข้า Netflix รายได้ 130 ล้านบาท - News</title></item>
          <item><title>เปิดตำนานเสือสมิงเขาขวาง ลี้ลับเมืองกาญจน์ - Folk</title></item>
        </channel></rss>"""
        fake_resp = MagicMock(ok=True, text=fake_rss)
        with patch("engine.ghost_seo_researcher.requests.get", return_value=fake_resp):
            pick = pick_seo_ghost_topic(
                history_records=[{"title": "พิธีผ่าจ้าน คืออะไร?", "legend_key": "ผ่าจ้าน"}],
            )
        self.assertIn("เสือสมิง", pick["topic"])
        self.assertNotIn("ทะลุร้อยล้าน", pick["topic"])
        self.assertNotIn("Netflix", pick["topic"])

    def test_photo_post_pipeline_never_repeats_reels(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            hist = Path(tmp) / "posted_stories.json"
            # Suppose reel already posted ผ่าจ้าน and หมอผี
            record_posted_story(title="พิธีผ่าจ้าน", category="ความเชื่อล้านนา", legend_key="ผ่าจ้าน", history_path=hist)
            record_posted_story(title="อาคมหมอผี", category="ความเชื่อโบราณ", legend_key="หมอผี", history_path=hist)
            out_png = Path(tmp) / "photo.png"
            with patch.dict(os.environ, {}, clear=True):
                res = run_ghost_photo_post_pipeline(output_path=out_png, publish=False, history_path=hist)
                self.assertTrue(out_png.exists() and out_png.stat().st_size > 50_000)
                with Image.open(out_png) as im:
                    self.assertEqual(im.size, (1080, 1350))
                self.assertNotIn("ผ่าจ้าน", res["title"])
                self.assertNotIn("หมอผี", res["title"])
                # Also ensure next reel won't repeat the photo post story
                record_posted_story(
                    title=res["title"],
                    category=res["category"],
                    history_path=hist,
                )
                next_reel = select_ghost_story(history_path=hist)
                self.assertNotEqual(next_reel.title, res["title"])
                self.assertEqual(publish_facebook_photo_post(out_png, next_reel), "skipped")

    def test_ai_illustrator_per_beat_fallback_preserves_partial_success(self) -> None:
        story = select_ghost_story(topic_prompt="พิธีผ่าจ้าน")
        fake_ok = MagicMock(ok=True, status_code=200, headers={"content-type": "application/json"})
        fake_ok.json.return_value = {"result": {"image": _fake_png_b64()}}
        fake_err = MagicMock(ok=False, status_code=429, text="daily neurons quota exceeded")
        calls = 0

        def _side_effect(*_args, **_kwargs):
            nonlocal calls
            calls += 1
            return fake_ok if calls <= 2 else fake_err

        with tempfile.TemporaryDirectory() as tmp:
            with (
                patch.dict(os.environ, {"CF_ACCOUNT_ID": "acc1", "CF_API_TOKEN": "tok1"}, clear=True),
                patch("engine.ai_illustrator.requests.post", side_effect=_side_effect),
            ):
                imgs = generate_story_beat_images(story, Path(tmp))
            self.assertIsNotNone(imgs)
            self.assertEqual(len(imgs), len(story.beats))
            for p in imgs:
                self.assertTrue(p.exists())

    def test_series_manager_caps_at_three_episodes_and_clears_after_finale(self) -> None:
        from engine.series_manager import (
            MAX_SERIES_EPISODES,
            advance_series_after_publish,
            load_active_series,
            pick_next_episode_or_plan,
        )

        self.assertEqual(MAX_SERIES_EPISODES, 3)
        full_story = select_ghost_story(topic_prompt="พิธีผ่าจ้าน")
        self.assertGreaterEqual(len(full_story.beats), 8)

        with tempfile.TemporaryDirectory() as tmp:
            sp = Path(tmp) / "active_series.json"
            # EP.1/3
            ep1, st1 = pick_next_episode_or_plan(lambda: full_story, series_path=sp)
            self.assertEqual(ep1.metadata["series_ep"], 1)
            self.assertEqual(ep1.metadata["series_total"], 3)
            self.assertIn("[EP.1/3]", ep1.title)
            self.assertEqual(ep1.metadata["series_badge"], "EP.1/3")
            # Preview (before advance) must NOT mutate state file
            self.assertIsNone(load_active_series(sp))
            advance_series_after_publish(st1, 1, series_path=sp)

            # EP.2/3
            ep2, st2 = pick_next_episode_or_plan(lambda: (_ for _ in ()).throw(AssertionError("should continue!")), series_path=sp)
            self.assertEqual(ep2.metadata["series_ep"], 2)
            self.assertIn("[EP.2/3]", ep2.title)
            advance_series_after_publish(st2, 2, series_path=sp)

            # EP.3/3 (finale)
            ep3, st3 = pick_next_episode_or_plan(lambda: (_ for _ in ()).throw(AssertionError("should continue!")), series_path=sp)
            self.assertEqual(ep3.metadata["series_ep"], 3)
            self.assertIn("[EP.3/3 ตอนจบ]", ep3.title)
            advance_series_after_publish(st3, 3, series_path=sp)

            # Cleared cleanly after EP.3/3
            self.assertIsNone(load_active_series(sp))

        # Short (<6 beats) standalone story stays single episode
        short_story = select_ghost_story(topic_prompt="ผีกระสือ")
        with tempfile.TemporaryDirectory() as tmp:
            sp = Path(tmp) / "active_series.json"
            s_out, s_state = pick_next_episode_or_plan(lambda: short_story, series_path=sp)
            self.assertIsNone(s_state)
            self.assertEqual(s_out.title, short_story.title)


if __name__ == "__main__":
    unittest.main()
