"""Isolated multi-platform publishers for Thai Ghost Reels.

Publishes independently to:
1. Facebook Page Reels (Graph API v27.0 via FB_PAGE_ID + FB_PAGE_TOKEN)
2. YouTube Shorts (Data API v3 via YT_CLIENT_ID + YT_CLIENT_SECRET + YT_REFRESH_TOKEN)
3. TikTok (Content Posting API v2 via TIKTOK_CLIENT_KEY/SECRET/REFRESH_TOKEN)
4. Telegram & GITHUB_STEP_SUMMARY copy-ready caption alerts
"""
from __future__ import annotations

import logging
import os
import re
import shutil
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

from engine.ghost_story_generator import GhostStory

logger = logging.getLogger(__name__)
YOUTUBE_PAUSE_UNTIL_UTC = datetime.fromisoformat("2026-12-24T03:08:00+00:00")  # 2026-12-24 10:08 ICT

GRAPH_VERSION = "v27.0"


def _facebook_link(video, post, token, fallback="published"):
    """Read-only lookup after upload. Never retry publishing for a link error."""
    from urllib.parse import urljoin, urlsplit
    import re
    video, post = str(video or ""), str(post or "")
    ids = list(dict.fromkeys(x for x in (video, post) if re.fullmatch(r"[0-9]+(?:_[0-9]+)?", x)))
    if token and ids:
        for attempt in range(3):
            for obj in ids:
                try:
                    result = requests.get(
                        f"https://graph.facebook.com/{GRAPH_VERSION}/{obj}",
                        params={"fields": "permalink_url"},
                        headers={"Authorization": f"Bearer {token}"}, timeout=5,
                    )
                    link = result.json().get("permalink_url") if result.ok else None
                    if not link:
                        continue
                    url = urljoin("https://www.facebook.com/", link)
                    parsed = urlsplit(url)
                    if parsed.scheme == "https" and parsed.hostname in ("facebook.com", "www.facebook.com", "m.facebook.com") and parsed.path.strip("/"):
                        return url
                except (requests.RequestException, ValueError, TypeError, AttributeError):
                    logger.warning("Facebook permalink lookup unavailable")
            if attempt < 2:
                time.sleep(3)
    logger.warning("Facebook permalink unconfirmed, using fallback")
    if video.isdigit():
        return f"https://www.facebook.com/watch/?v={video}"
    if re.fullmatch(r"[0-9]+_[0-9]+", post):
        page, item = post.split("_")
        return f"https://www.facebook.com/{page}/posts/{item}"
    return fallback
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"
YOUTUBE_UPLOAD_URL = (
    "https://www.googleapis.com/upload/youtube/v3/videos"
    "?uploadType=resumable&part=snippet,status"
)
TIKTOK_TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
TIKTOK_INBOX_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/"
TIKTOK_DIRECT_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/video/init/"


def _meta_safe_title(title: str, max_chars: int = 65, max_bytes: int = 180) -> str:
    """Truncates Reel title safely under Meta UTF-8 byte & filename limits (avoids error 1363143)."""
    cleaned = " ".join(title.replace(";", " ").replace("/", " ").split())
    out = ""
    for ch in cleaned[:max_chars]:
        if len((out + ch).encode("utf-8")) > max_bytes:
            break
        out += ch
    return out.strip()


def publish_facebook_reel(video_path: Path, story: GhostStory) -> str:
    """Publishes MP4 Reel to configured Facebook Page (`FB_PAGE_ID` + `FB_PAGE_TOKEN`)."""
    page_id = os.environ.get("FB_PAGE_ID", "").strip()
    token = os.environ.get("FB_PAGE_TOKEN", "").strip()
    if not (page_id and token):
        return "skipped"

    start_url = f"https://graph.facebook.com/{GRAPH_VERSION}/{page_id}/video_reels"
    video_bytes = video_path.read_bytes()
    post_id = video_id = None
    last_err: Exception | None = None
    for attempt in range(1, 4):
        try:
            start_resp = requests.post(
                start_url,
                data={"upload_phase": "START", "access_token": token},
                timeout=30,
            )
            if not start_resp.ok:
                raise RuntimeError(f"Meta START failed ({start_resp.status_code}): {start_resp.text[:300]}")

            start_data = start_resp.json()
            video_id = start_data.get("video_id")
            upload_url = start_data.get("upload_url")
            if not (video_id and upload_url):
                raise RuntimeError(f"Meta START missing video_id/upload_url: {start_data}")

            up_resp = requests.post(
                upload_url,
                headers={
                    "Authorization": f"OAuth {token}",
                    "offset": "0",
                    "file_size": str(len(video_bytes)),
                    "Content-Type": "application/octet-stream",
                },
                data=video_bytes,
                timeout=300,
            )
            if not up_resp.ok:
                raise RuntimeError(f"Meta upload failed ({up_resp.status_code}): {up_resp.text[:300]}")

            finish_data = {
                "upload_phase": "FINISH",
                "video_id": video_id,
                "video_state": "PUBLISHED",
                "title": _meta_safe_title(story.title),
                "description": story.caption,
                "access_token": token,
            }
            fin_resp = requests.post(start_url, data=finish_data, timeout=30)
            if not fin_resp.ok and "1363143" in fin_resp.text:
                logger.warning("Meta FINISH rejected title length (1363143); retrying without title...")
                finish_data.pop("title", None)
                fin_resp = requests.post(start_url, data=finish_data, timeout=30)
            if not fin_resp.ok:
                raise RuntimeError(f"Meta FINISH failed ({fin_resp.status_code}): {fin_resp.text[:300]}")

            fin = fin_resp.json()
            post_id = fin.get("post_id") or fin.get("video_id") or video_id
            last_err = None
            break
        except Exception as exc:
            last_err = exc
            if "190" in str(exc) or attempt >= 3:
                break
            wait_s = 12 * attempt
            logger.warning("Meta Reel attempt %d/3 failed (%s); retrying in %ds...", attempt, exc, wait_s)
            time.sleep(wait_s)

    if last_err is not None:
        logger.warning("Meta Reel failed after 3 attempts (%s); falling back to /{page_id}/videos...", last_err)
        vr = None
        for host in ("graph-video.facebook.com", "graph.facebook.com"):
            with video_path.open("rb") as fh:
                vr = requests.post(
                    f"https://{host}/{GRAPH_VERSION}/{page_id}/videos",
                    data={"description": story.caption, "title": _meta_safe_title(story.title), "published": "true", "access_token": token},
                    files={"source": (video_path.name, fh, "video/mp4")},
                    timeout=300,
                )
            if vr.ok:
                break
            logger.warning("Fallback /{page_id}/videos on %s failed (%s): %s", host, vr.status_code, vr.text[:250])
        if not (vr and vr.ok):
            raise RuntimeError(f"{last_err} | fallback={vr.status_code if vr else 'none'}: {vr.text[:200] if vr else ''}")
        video_id = post_id = vr.json().get("id")

    return _facebook_link(video_id, post_id, token)


def publish_facebook_photo_post(
    image_path: Path,
    story: GhostStory,
    caption_override: str = "",
) -> str:
    """Publishes a 1080x1350 ghost folklore story card + narrative caption to Facebook Page."""
    page_id = os.environ.get("FB_PAGE_ID", "").strip()
    token = os.environ.get("FB_PAGE_TOKEN", "").strip()
    if not (page_id and token):
        return "skipped"

    caption = (caption_override or story.caption).strip()
    photos_url = f"https://graph.facebook.com/{GRAPH_VERSION}/{page_id}/photos"
    resp = None
    for attempt in range(1, 4):
        with image_path.open("rb") as fh:
            resp = requests.post(
                photos_url,
                data={"caption": caption, "published": "true", "access_token": token},
                files={"source": (image_path.name, fh, "image/png")},
                timeout=60,
            )
        if resp.ok or resp.status_code < 500 or attempt >= 3:
            break
        logger.warning("Meta Photo Post HTTP %s; retrying in %ds...", resp.status_code, 10 * attempt)
        time.sleep(10 * attempt)
    if not resp.ok:
        raise RuntimeError(f"Meta Photo Post failed ({resp.status_code}): {resp.text[:300]}")
    data = resp.json()
    post_id = data.get("post_id") or data.get("id") or ""
    return f"https://www.facebook.com/{post_id}" if post_id else "published"


def build_youtube_ghost_metadata(story: GhostStory, privacy_status: str = "public") -> dict[str, Any]:
    """Builds validated YouTube Data API v3 metadata tailored for Thai horror Shorts."""
    clean_title = " ".join(story.title.replace("<", "‹").replace(">", "›").split())
    title = clean_title if len(clean_title) <= 100 else clean_title[:99].rstrip() + "…"
    desc = story.caption.replace("<", "‹").replace(">", "›").strip()
    if "#shorts" not in desc.lower():
        desc = f"{desc}\n\n#Shorts"
    tags = [t.lstrip("#") for t in (story.hashtags or []) if t.strip("#")][:12]
    for base in ("Shorts", "เรื่องผี", "เล่าเรื่องผี", "เรื่องสยองขวัญ", "หลอนก่อนนอน"):
        if base not in tags:
            tags.append(base)
    return {
        "snippet": {
            "title": title,
            "description": desc[:4900],
            "tags": tags,
            "categoryId": os.environ.get("YT_CATEGORY_ID", "24"),
            "defaultLanguage": "th",
            "defaultAudioLanguage": "th",
        },
        "status": {
            "privacyStatus": privacy_status if privacy_status in {"public", "unlisted", "private"} else "public",
            "selfDeclaredMadeForKids": False,
        },
    }


def publish_youtube_short(video_path: Path, story: GhostStory) -> str:
    """Uploads vertical ghost Reel to dedicated YouTube channel if YT_* secrets are set."""
    cid = os.environ.get("YT_CLIENT_ID", "").strip()
    csec = os.environ.get("YT_CLIENT_SECRET", "").strip()
    rtok = os.environ.get("YT_REFRESH_TOKEN", "").strip()
    if not (cid and csec and rtok):
        return "skipped"
    if os.environ.get("YT_DISABLE_PAUSE") != "1" and datetime.now(timezone.utc) < YOUTUBE_PAUSE_UNTIL_UTC:
        logger.info("YouTube upload paused until %s (72h cooldown; Facebook/TikTok unaffected)", YOUTUBE_PAUSE_UNTIL_UTC.isoformat())
        return "paused_72h"

    tok_resp = requests.post(
        GOOGLE_TOKEN_URL,
        data={"client_id": cid, "client_secret": csec, "refresh_token": rtok, "grant_type": "refresh_token"},
        timeout=30,
    )
    if not tok_resp.ok:
        raise RuntimeError(f"YouTube token refresh failed ({tok_resp.status_code}): {tok_resp.text[:300]}")
    access_token = tok_resp.json().get("access_token", "").strip()
    if not access_token:
        raise RuntimeError("YouTube token response missing access_token")

    file_size = video_path.stat().st_size
    meta = build_youtube_ghost_metadata(story, privacy_status=os.environ.get("YT_PRIVACY_STATUS", "public"))
    init_resp = requests.post(
        YOUTUBE_UPLOAD_URL,
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=UTF-8",
            "X-Upload-Content-Length": str(file_size),
            "X-Upload-Content-Type": "video/mp4",
        },
        json=meta,
        timeout=30,
    )
    if init_resp.status_code not in (200, 201):
        raise RuntimeError(f"YouTube upload init failed ({init_resp.status_code}): {init_resp.text[:300]}")
    upload_uri = init_resp.headers.get("Location") or init_resp.headers.get("location")
    if not upload_uri:
        raise RuntimeError("YouTube upload init missing Location header")

    chunk_size = 4 * 1024 * 1024
    offset = 0
    with video_path.open("rb") as fh:
        while offset < file_size:
            fh.seek(offset)
            chunk = fh.read(chunk_size)
            if not chunk:
                break
            end = offset + len(chunk) - 1
            put_resp = requests.put(
                upload_uri,
                headers={
                    "Content-Length": str(len(chunk)),
                    "Content-Range": f"bytes {offset}-{end}/{file_size}",
                    "Content-Type": "video/mp4",
                },
                data=chunk,
                timeout=120,
            )
            if put_resp.status_code in (200, 201):
                vid = put_resp.json().get("id", "").strip()
                if not vid:
                    raise RuntimeError("YouTube upload finished without video ID")
                return f"https://www.youtube.com/shorts/{vid}"
            if put_resp.status_code == 308:
                m = re.search(r"bytes=0-(\d+)", put_resp.headers.get("Range", ""))
                offset = int(m.group(1)) + 1 if m else end + 1
                continue
            raise RuntimeError(f"YouTube chunk failed ({put_resp.status_code}): {put_resp.text[:300]}")
    raise RuntimeError("YouTube chunk upload reached EOF without confirmation")


def _persist_rotated_tiktok_token(new_token: str) -> None:
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    gh_token = (os.environ.get("GH_PAT") or os.environ.get("GH_TOKEN") or "").strip()
    gh_bin = shutil.which("gh")
    if not (new_token and repo and gh_token and gh_bin):
        return
    try:
        subprocess.run(
            [gh_bin, "secret", "set", "TIKTOK_REFRESH_TOKEN", "--repo", repo, "--body", new_token],
            env=dict(os.environ, GH_TOKEN=gh_token),
            check=True,
            capture_output=True,
            text=True,
            timeout=20,
        )
    except Exception as exc:
        logger.warning("Could not persist rotated TIKTOK_REFRESH_TOKEN: %s", exc)


def publish_tiktok_ghost_video(video_path: Path, story: GhostStory) -> str:
    """Uploads ghost Reel to TikTok (inbox draft or direct post) if TIKTOK_* secrets are set."""
    ck = os.environ.get("TIKTOK_CLIENT_KEY", "").strip()
    cs = os.environ.get("TIKTOK_CLIENT_SECRET", "").strip()
    rt = os.environ.get("TIKTOK_REFRESH_TOKEN", "").strip()
    if not (ck and cs and rt):
        return "skipped"

    tok_resp = requests.post(
        TIKTOK_TOKEN_URL,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        data={"client_key": ck, "client_secret": cs, "grant_type": "refresh_token", "refresh_token": rt},
        timeout=30,
    )
    if not tok_resp.ok:
        raise RuntimeError(f"TikTok token refresh failed ({tok_resp.status_code}): {tok_resp.text[:300]}")
    tok = tok_resp.json()
    access_token = str(tok.get("access_token", "")).strip()
    if not access_token:
        raise RuntimeError(f"TikTok token response missing access_token: {tok}")
    rotated = str(tok.get("refresh_token", "")).strip() or rt
    if rotated != rt:
        _persist_rotated_tiktok_token(rotated)

    mode = os.environ.get("TIKTOK_PUBLISH_MODE", "inbox").strip().lower()
    if mode not in {"inbox", "direct"}:
        mode = "inbox"

    file_size = video_path.stat().st_size
    chunk_size = file_size if file_size <= 64 * 1024 * 1024 else 10 * 1024 * 1024
    total_chunks = 1 if file_size <= 64 * 1024 * 1024 else max(1, file_size // chunk_size)
    payload: dict[str, Any] = {
        "source_info": {
            "source": "FILE_UPLOAD",
            "video_size": file_size,
            "chunk_size": chunk_size,
            "total_chunk_count": total_chunks,
        }
    }
    if mode == "direct":
        privacy = os.environ.get("TIKTOK_PRIVACY_LEVEL", "SELF_ONLY").strip().upper()
        payload["post_info"] = {
            "title": " ".join(story.caption.split())[:2199],
            "privacy_level": privacy,
            "disable_duet": False,
            "disable_comment": False,
            "disable_stitch": False,
        }

    endpoint = TIKTOK_INBOX_INIT_URL if mode == "inbox" else TIKTOK_DIRECT_INIT_URL
    init_resp = requests.post(
        endpoint,
        headers={"Authorization": f"Bearer {access_token}", "Content-Type": "application/json; charset=UTF-8"},
        json=payload,
        timeout=30,
    )
    if not init_resp.ok:
        raise RuntimeError(f"TikTok init failed ({init_resp.status_code}): {init_resp.text[:300]}")
    data = init_resp.json().get("data") or {}
    publish_id = str(data.get("publish_id", "")).strip()
    upload_url = str(data.get("upload_url", "")).strip()
    if not (publish_id and upload_url):
        raise RuntimeError(f"TikTok init missing publish_id/upload_url: {init_resp.text[:300]}")

    offset = 0
    with video_path.open("rb") as fh:
        for idx in range(total_chunks):
            fh.seek(offset)
            chunk = fh.read(file_size - offset if idx == total_chunks - 1 else chunk_size)
            end = offset + len(chunk) - 1
            put_resp = requests.put(
                upload_url,
                headers={
                    "Content-Type": "video/mp4",
                    "Content-Length": str(len(chunk)),
                    "Content-Range": f"bytes {offset}-{end}/{file_size}",
                },
                data=chunk,
                timeout=120,
            )
            if put_resp.status_code not in (200, 201, 204, 206):
                raise RuntimeError(f"TikTok chunk upload failed ({put_resp.status_code}): {put_resp.text[:300]}")
            offset = end + 1
    return f"tiktok:{mode}:{publish_id}"


def notify_ghost_caption(story: GhostStory, results: dict[str, str]) -> None:
    """Writes copy-ready caption to GITHUB_STEP_SUMMARY and Telegram (if configured)."""
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY", "").strip()
    if summary_path:
        try:
            with Path(summary_path).open("a", encoding="utf-8") as fh:
                fh.write(
                    f"\n## 🕯️ สรุปผลคลิปเรื่องผี: {story.title}\n"
                    f"- **Facebook:** {results.get('facebook', 'skipped')}\n"
                    f"- **YouTube:** {results.get('youtube', 'skipped')}\n"
                    f"- **TikTok:** {results.get('tiktok', 'skipped')}\n\n"
                    f"```text\n{story.caption}\n```\n"
                )
        except Exception as exc:
            logger.warning("GITHUB_STEP_SUMMARY write failed: %s", exc)

    bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    chat_id = os.environ.get("TELEGRAM_CHAT_ID", "").strip()
    if not (bot_token and chat_id):
        return
    api_url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    status_msg = (
        f"🕯️ คลิปเรื่องผีใหม่พร้อมแล้ว: {story.title}\n"
        f"📘 Facebook: {results.get('facebook', 'skipped')}\n"
        f"▶️ YouTube: {results.get('youtube', 'skipped')}\n"
        f"🎵 TikTok: {results.get('tiktok', 'skipped')}\n\n"
        f"👇 กดค้างคัดลอกแคปชันถัดไปได้เลยครับ"
    )
    for text in (status_msg, story.caption):
        try:
            requests.post(
                api_url,
                json={"chat_id": chat_id, "text": text, "disable_web_page_preview": True},
                timeout=15,
            )
        except Exception as exc:
            logger.warning("Telegram ghost notify failed: %s", exc)


def publish_all_channels(video_path: Path, story: GhostStory) -> dict[str, str]:
    """Safely publishes across Facebook, YouTube, and TikTok independently."""
    results: dict[str, str] = {}
    for key, fn in (
        ("facebook", publish_facebook_reel),
        ("youtube", publish_youtube_short),
        ("tiktok", publish_tiktok_ghost_video),
    ):
        try:
            results[key] = fn(video_path, story)
        except Exception as exc:
            logger.error("%s publish failed: %s", key, exc)
            results[key] = f"error: {exc}"

    notify_ghost_caption(story, results)
    return results
