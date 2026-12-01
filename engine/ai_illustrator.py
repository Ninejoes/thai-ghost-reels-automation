"""Per-beat DODI-style 2D folklore AI illustrator via Cloudflare Workers AI (free tier)."""
from __future__ import annotations

import base64
import logging
import os
from io import BytesIO
from pathlib import Path

import requests
from PIL import Image, ImageOps

from engine.ghost_story_generator import GhostBeat, GhostStory

logger = logging.getLogger(__name__)

STYLE_PREFIX = (
    "2D anime storybook manhua illustration in warm golden sunset and terracotta lighting, "
    "clean crisp dark-brown ink outlines, flat matte cel-shading, Studio Ghibli & Thai folklore aesthetic, "
    "expressive Southeast Asian characters clearly performing the scene action in foreground, "
    "vertical 9:16 portrait composition, no text, no watermark, no speech bubble. Scene: "
)


def is_cloudflare_ai_configured() -> bool:
    return bool(
        os.environ.get("CF_ACCOUNT_ID", "").strip()
        and os.environ.get("CF_API_TOKEN", "").strip()
    )


def _decode_and_fit_portrait(raw_bytes: bytes, out_path: Path) -> Path:
    im = Image.open(BytesIO(raw_bytes)).convert("RGB")
    fitted = ImageOps.fit(im, (1080, 1920), method=Image.Resampling.LANCZOS)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fitted.save(out_path, "JPEG", quality=92, optimize=True)
    return out_path


def generate_beat_illustration(
    prompt: str,
    out_path: Path,
    account_id: str,
    api_token: str,
    timeout: int = 90,
) -> Path:
    """Generates a 9:16 2D DODI-style scene via Cloudflare Workers AI (Lucid -> FLUX fallback)."""
    full_prompt = f"{STYLE_PREFIX}{prompt.strip()}"
    headers = {"Authorization": f"Bearer {api_token}"}

    # Primary: @cf/leonardo/lucid-origin (native 9:16 portrait, clean anime storybook style)
    lucid_url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/@cf/leonardo/lucid-origin"
    try:
        r = requests.post(
            lucid_url,
            headers=headers,
            json={"prompt": full_prompt, "width": 576, "height": 1024, "steps": 15},
            timeout=timeout,
        )
        if r.ok:
            b = base64.b64decode(r.json()["result"]["image"]) if "json" in r.headers.get("content-type", "") else r.content
            return _decode_and_fit_portrait(b, out_path)
        logger.warning("Cloudflare lucid-origin HTTP %s: %s", r.status_code, r.text[:200])
    except Exception as exc:
        logger.warning("Cloudflare lucid-origin error: %s", exc)

    # Secondary fallback: @cf/black-forest-labs/flux-1-schnell (fast, ultra-low neuron cost)
    flux_url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/@cf/black-forest-labs/flux-1-schnell"
    r2 = requests.post(
        flux_url,
        headers=headers,
        json={"prompt": full_prompt, "steps": 6},
        timeout=timeout,
    )
    if not r2.ok:
        raise RuntimeError(f"Cloudflare FLUX fallback failed ({r2.status_code}): {r2.text[:250]}")
    b2 = base64.b64decode(r2.json()["result"]["image"]) if "json" in r2.headers.get("content-type", "") else r2.content
    return _decode_and_fit_portrait(b2, out_path)


def generate_story_beat_images(
    story: GhostStory,
    work_dir: Path,
) -> list[Path] | None:
    """Generates one matching 2D illustration per story beat when CF credentials exist."""
    acc = os.environ.get("CF_ACCOUNT_ID", "").strip()
    tok = os.environ.get("CF_API_TOKEN", "").strip()
    if not (acc and tok):
        return None

    gen_dir = work_dir / "ai_scenes"
    gen_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for idx, beat in enumerate(story.beats):
        scene_desc = (beat.visual_prompt or f"{beat.headline}, {beat.visual_cue}, {story.category}").strip()
        out_p = gen_dir / f"beat_{idx:02d}_{beat.beat_id}.jpg"
        try:
            logger.info("Generating AI illustration for beat %d/%d (%s)...", idx + 1, len(story.beats), beat.beat_id)
            paths.append(generate_beat_illustration(scene_desc, out_p, acc, tok))
        except Exception as exc:
            logger.warning("AI illustration failed on beat %d: %s", idx + 1, exc)
            return None
    return paths
