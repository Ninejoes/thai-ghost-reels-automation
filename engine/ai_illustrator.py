"""Per-beat authentic Thai 2D storybook cartoon AI illustrator via Cloudflare Workers AI."""
from __future__ import annotations

import base64
import hashlib
import logging
import os
from io import BytesIO
from pathlib import Path

import requests
from PIL import Image, ImageOps

from engine.ghost_story_generator import GhostStory

logger = logging.getLogger(__name__)

# Authentic rural Thai traditional 2D storybook cartoon style (pure positive Thai description)
STYLE_PREFIX = (
    "Authentic Thai traditional 2D storybook cartoon illustration, warm golden-amber dusk and terracotta tropical lighting, "
    "hand-drawn dark brown ink outlines, flat painterly shading, genuine rural Thai characters with warm tan-brown skin and black hair "
    "wearing traditional Thai village clothing (pha thung sarong, khao krasao blouse, mohom shirt, pha khao ma waistcloth), "
    "traditional Thai wooden teak stilt houses (ruen thai), earthen clay water jars, tropical banana trees, and northern Thai temple roofs, "
    "vertical 9:16 portrait composition, clean borderless illustration without text, letters, or speech bubbles. Scene: "
)

# 4 rotating cinematic horror color moods so consecutive clips never look identical
HORROR_STYLE_PALETTES: list[tuple[str, str]] = [
    (
        "moonlit_indigo",
        "Authentic Thai traditional 2D dark folklore illustration, deep midnight-indigo moonlight, cold silver rim lighting, drifting ground mist, "
        "hand-drawn crisp ink outlines, painterly shadows, genuine rural Thai characters and traditional teak wooden stilt houses (ruen thai), "
        "vertical 9:16 portrait composition, clean borderless illustration without text, letters, or speech bubbles. ",
    ),
    (
        "lantern_crimson",
        "Authentic Thai traditional 2D horror storybook illustration, dramatic blood-orange oil lantern chiaroscuro, deep charcoal shadows, swirling incense smoke, "
        "hand-drawn dark ink outlines, atmospheric painterly brushwork, rural Thai village settings, temple eaves, and earthen jars, "
        "vertical 9:16 portrait composition, clean borderless illustration without text, letters, or speech bubbles. ",
    ),
    (
        "jade_swamp_mist",
        "Authentic Thai traditional 2D mystery folklore illustration, haunted emerald-teal bamboo fog, ghostly pale rim light, wet monsoon reflections on wooden planks, "
        "hand-drawn ink linework, rich layered depth, authentic Thai village clothing and tropical foliage, "
        "vertical 9:16 portrait composition, clean borderless illustration without text, letters, or speech bubbles. ",
    ),
    (
        "sepia_woodblock",
        "Authentic Thai vintage folk ink-and-woodblock 2D illustration, flickering golden candle glow against deep umber shadows, antique paper grain atmosphere, "
        "expressive dark ink outlines, dramatic Thai folklore silhouettes and spirit-house rooftops, "
        "vertical 9:16 portrait composition, clean borderless illustration without text, letters, or speech bubbles. ",
    ),
]

CAMERA_SHOT_DIRECTIONS: list[str] = [
    "Wide establishing cinematic angle showing eerie atmosphere and depth. ",
    "Low-angle looming perspective creating dread and towering shadows. ",
    "Dramatic over-the-shoulder viewpoint lit by a dim oil lantern. ",
    "Tense medium close-up highlighting fearful eyes and shadow play. ",
    "Silhouette composition framed through a traditional wooden doorway or banana leaves. ",
    "Deep perspective corridor view with drifting mist and negative space. ",
    "High-angle eerie village view looking down toward flickering warm light. ",
    "Stark chiaroscuro climax framing with glowing focal point in darkness. ",
]


def _pick_style_for_story(seed_text: str) -> tuple[str, str]:
    digest = hashlib.sha256((seed_text or "ghost").encode("utf-8")).digest()
    return HORROR_STYLE_PALETTES[digest[0] % len(HORROR_STYLE_PALETTES)]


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


def _call_lucid_origin(full_prompt: str, account_id: str, api_token: str, timeout: int = 90) -> bytes:
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/@cf/leonardo/lucid-origin"
    r = requests.post(
        url,
        headers={"Authorization": f"Bearer {api_token}"},
        json={"prompt": full_prompt, "width": 576, "height": 1024, "steps": 12},
        timeout=timeout,
    )
    if not r.ok:
        raise RuntimeError(f"lucid-origin HTTP {r.status_code}: {r.text[:200]}")
    return base64.b64decode(r.json()["result"]["image"]) if "json" in r.headers.get("content-type", "") else r.content


def _call_flux_schnell(full_prompt: str, account_id: str, api_token: str, timeout: int = 90) -> bytes:
    url = f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/run/@cf/black-forest-labs/flux-1-schnell"
    r = requests.post(
        url,
        headers={"Authorization": f"Bearer {api_token}"},
        json={"prompt": full_prompt, "steps": 8},
        timeout=timeout,
    )
    if not r.ok:
        raise RuntimeError(f"flux-1-schnell HTTP {r.status_code}: {r.text[:250]}")
    return base64.b64decode(r.json()["result"]["image"]) if "json" in r.headers.get("content-type", "") else r.content


def generate_beat_illustration(
    prompt: str,
    out_path: Path,
    account_id: str,
    api_token: str,
    timeout: int = 90,
    prefer_flux: bool = False,
    style_prefix: str | None = None,
    camera_hint: str = "",
) -> Path:
    """Generates a 9:16 2D Thai folklore scene via Cloudflare Workers AI (Lucid or FLUX)."""
    chosen_prefix = style_prefix or STYLE_PREFIX
    full_prompt = f"{chosen_prefix}{camera_hint}Scene: {prompt.strip()}"

    if not prefer_flux:
        try:
            raw = _call_lucid_origin(full_prompt, account_id, api_token, timeout=timeout)
            return _decode_and_fit_portrait(raw, out_path)
        except Exception as exc:
            logger.warning("Cloudflare lucid-origin fallback to FLUX: %s", exc)

    raw_flux = _call_flux_schnell(full_prompt, account_id, api_token, timeout=timeout)
    return _decode_and_fit_portrait(raw_flux, out_path)


def _select_lucid_indices(total_beats: int, max_lucid: int) -> set[int]:
    """Allocates high-detail Lucid calls to opening, conflict, ritual, and climax beats within 10k Neuron limit."""
    if max_lucid <= 0 or total_beats <= 0:
        return set()
    if max_lucid >= total_beats:
        return set(range(total_beats))
    # Prioritize Hook (0), Story escalation/climax center, and Resolution, spaced evenly
    chosen = {0}
    step = (total_beats - 1) / max(1, max_lucid - 1)
    for k in range(1, max_lucid):
        chosen.add(min(total_beats - 1, round(k * step)))
    idx = 1
    while len(chosen) < max_lucid and idx < total_beats:
        chosen.add(idx)
        idx += 1
    return chosen


def generate_story_beat_images(
    story: GhostStory,
    work_dir: Path,
) -> list[Path] | None:
    """Generates one matching Thai cartoon illustration per beat within the 10,000 Neurons/day free budget."""
    override_dir = os.environ.get("SCENES_OVERRIDE_DIR", "").strip()
    if override_dir:
        cand = sorted(
            p for p in Path(override_dir).iterdir()
            if p.is_file() and p.suffix.lower() in {".jpg", ".jpeg", ".png", ".webp"}
        )
        if len(cand) >= len(story.beats):
            logger.info("Using %d pre-rendered custom scenes from SCENES_OVERRIDE_DIR", len(story.beats))
            return cand[: len(story.beats)]

    acc = os.environ.get("CF_ACCOUNT_ID", "").strip()
    tok = os.environ.get("CF_API_TOKEN", "").strip()
    if not (acc and tok):
        return None

    mode = os.environ.get("CF_IMAGE_MODEL", "hybrid").strip().lower()
    # 2 Lucid hero beats (opening hook + climax ~3,100 Neurons) + FLUX beats (~100 each) ≈ 3,700/Reel (safe <10k/day)
    max_lucid_env = os.environ.get("MAX_LUCID_IMAGES", "2").strip()
    max_lucid = int(max_lucid_env) if max_lucid_env.isdigit() else 2
    style_name, style_prefix = _pick_style_for_story(story.title)
    logger.info("Using rotating horror art style [%s] for: %s", style_name, story.title[:48])
    if mode == "flux":
        lucid_indices: set[int] = set()
    elif mode == "lucid":
        lucid_indices = set(range(len(story.beats)))
    else:
        lucid_indices = _select_lucid_indices(len(story.beats), max_lucid)

    from engine.dark_scenes import resolve_cohesive_still_scenes

    fallback_scenes = resolve_cohesive_still_scenes(
        story,
        Path(__file__).resolve().parent.parent / "assets" / "scenes",
    )

    gen_dir = work_dir / "ai_scenes"
    gen_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    ai_ok_count = 0
    quota_exhausted = False
    for idx, beat in enumerate(story.beats):
        scene_desc = (beat.visual_prompt or f"{beat.headline}, {beat.visual_cue}, {story.category}").strip()
        cam_hint = CAMERA_SHOT_DIRECTIONS[idx % len(CAMERA_SHOT_DIRECTIONS)]
        out_p = gen_dir / f"beat_{idx:02d}_{beat.beat_id}.jpg"
        prefer_flux = idx not in lucid_indices
        if quota_exhausted:
            if idx < len(fallback_scenes) and fallback_scenes[idx].is_file():
                paths.append(fallback_scenes[idx])
                continue
            return None
        try:
            model_tag = "flux-1-schnell" if prefer_flux else "lucid-origin"
            logger.info("Generating Thai cartoon beat %d/%d (%s via %s)...", idx + 1, len(story.beats), beat.beat_id, model_tag)
            paths.append(
                generate_beat_illustration(
                    scene_desc,
                    out_p,
                    acc,
                    tok,
                    prefer_flux=prefer_flux,
                    style_prefix=style_prefix,
                    camera_hint=cam_hint,
                )
            )
            ai_ok_count += 1
        except Exception as exc:
            err_low = str(exc).lower()
            if "429" in err_low or "4006" in err_low or "neurons" in err_low or "daily free allocation" in err_low:
                quota_exhausted = True
                logger.warning("Cloudflare AI daily Neurons quota reached on beat %d; switching remaining beats cleanly to still folklore art.", idx + 1)
            else:
                logger.warning("AI illustration failed on beat %d (%s); using cohesive still fallback for this beat", idx + 1, exc)
            if idx < len(fallback_scenes) and fallback_scenes[idx].is_file():
                paths.append(fallback_scenes[idx])
            else:
                return None
    if ai_ok_count == 0:
        return None
    return paths
