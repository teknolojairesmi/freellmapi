"""Direct publishing through each platform's own official API (free).

User decision 2026-12-18: the Metricool Free plan allows only 20 posts a month
and has no API, so the studio posts directly with the official, OAuth-based
APIs. No passwords are ever used; every credential is an OAuth token the user
created in the platform's own developer console and stored as a GitHub secret.

- YouTube Data API v3: resumable upload, uploaded as private with
  status.publishAt, so YouTube itself publishes at the exact slot time.
- Instagram API with Instagram Login (graph.instagram.com): REELS container
  from a public video URL, then media_publish at the slot time.
- TikTok Content Posting API (Direct Post): FILE_UPLOAD at the slot time.
  Until TikTok audits the app, TikTok only allows private (SELF_ONLY) posts.

Tokens and secrets are never printed or logged; error texts are scrubbed.
"""
from __future__ import annotations

import time
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

import requests

from .config import Settings

YT_TOKEN = "https://oauth2.googleapis.com/token"
YT_UPLOAD = "https://www.googleapis.com/upload/youtube/v3/videos"
YT_VIDEOS = "https://www.googleapis.com/youtube/v3/videos"
IG_HOST = "https://graph.instagram.com"
TT_HOST = "https://open.tiktokapis.com"


class PlatformError(RuntimeError):
    """A failure that happened before anything was published (safe to retry)."""


class UncertainError(RuntimeError):
    """The publish call may have gone through; never retried automatically."""


def _scrub(settings: Settings, text: str) -> str:
    for secret in (settings.youtube_client_secret, settings.youtube_refresh_token, settings.instagram_token,
                   settings.tiktok_client_secret, settings.tiktok_refresh_token):
        if secret:
            text = text.replace(secret, "***")
    return text[:500]


def _check(settings: Settings, r: requests.Response, what: str) -> dict:
    try:
        body = r.json()
    except ValueError:
        body = {}
    if r.status_code >= 300:
        raise PlatformError(_scrub(settings, f"{what}: HTTP {r.status_code} {r.text}"))
    return body


def configured(settings: Settings, platform: str) -> bool:
    if platform == "youtube":
        return bool(settings.youtube_client_id and settings.youtube_client_secret and settings.youtube_refresh_token)
    if platform == "instagram":
        return bool(settings.instagram_token)
    if platform == "tiktok":
        return bool(settings.tiktok_client_key and settings.tiktok_client_secret and settings.tiktok_refresh_token)
    return False


def _utc(settings: Settings, when: str) -> str:
    local = datetime.fromisoformat(when).replace(tzinfo=ZoneInfo(settings.timezone))
    return local.astimezone(ZoneInfo("UTC")).strftime("%Y-%m-%dT%H:%M:%SZ")


# --------------------------------------------------------------------------- YouTube
def youtube_token(settings: Settings) -> str:
    r = requests.post(YT_TOKEN, timeout=30, data={
        "client_id": settings.youtube_client_id, "client_secret": settings.youtube_client_secret,
        "refresh_token": settings.youtube_refresh_token, "grant_type": "refresh_token"})
    return _check(settings, r, "YouTube token")["access_token"]


def youtube_upload(settings: Settings, path: Path, cap: dict[str, Any], description: str,
                   when: str | None, privacy: str = "private") -> dict:
    """Upload one video.

    - privacy="public": published at once (the daily run calls this at the slot).
    - privacy="private" with `when`: private, YouTube publishes it at `when`.
    - privacy="private" without `when`: stays private for good (test uploads).
    """
    if privacy not in ("public", "private"):
        raise PlatformError(f"YouTube: unsupported privacy {privacy!r}")
    token = youtube_token(settings)
    title = (cap.get("title") or "").strip()[:100] or "Teknoloji"
    status = {"privacyStatus": privacy, "selfDeclaredMadeForKids": False, "containsSyntheticMedia": True}
    if when and privacy == "private":
        status["publishAt"] = _utc(settings, when)
    meta = {
        "snippet": {"title": title, "description": description[:4900], "tags": cap.get("tags", [])[:15],
                    "categoryId": "28", "defaultLanguage": "tr", "defaultAudioLanguage": "tr"},
        "status": status,
    }
    size = path.stat().st_size
    r = requests.post(YT_UPLOAD, params={"uploadType": "resumable", "part": "snippet,status"}, json=meta,
                      timeout=60, headers={"Authorization": f"Bearer {token}", "X-Upload-Content-Type": "video/mp4",
                                           "X-Upload-Content-Length": str(size)})
    _check(settings, r, "YouTube upload start")
    session = r.headers.get("Location")
    if not session:
        raise PlatformError("YouTube upload start: no upload session")
    try:
        with path.open("rb") as f:
            up = requests.put(session, data=f, timeout=900,
                              headers={"Authorization": f"Bearer {token}", "Content-Type": "video/mp4"})
    except requests.RequestException as exc:
        raise UncertainError(_scrub(settings, f"YouTube upload interrupted: {exc}")) from exc
    if up.status_code >= 300:
        raise UncertainError(_scrub(settings, f"YouTube upload: HTTP {up.status_code} {up.text}"))
    vid = up.json()["id"]
    state = "uploaded" if privacy == "public" else ("scheduled" if when else "private")
    return {"id": vid, "status": state, "link": f"https://youtube.com/shorts/{vid}"}


def youtube_publish(settings: Settings, path: Path, cap: dict[str, Any], description: str) -> dict:
    """Upload as PUBLIC, then read the privacy back from YouTube.

    Only a video that YouTube itself reports as public counts as published.
    If YouTube keeps it private (for example an API project it has locked to
    private), the result is "private_locked": uploaded, not published, and
    never uploaded again automatically (that would make a duplicate).
    """
    out = youtube_upload(settings, path, cap, description, None, privacy="public")
    try:
        st = youtube_privacy(settings, out["id"])
    except (PlatformError, requests.RequestException) as exc:
        # The upload went through; only the read-back failed. Status sync
        # checks it again later, so this is "uploaded", not an error to retry.
        return {**out, "status": "uploaded", "privacy": f"okunamadı: {type(exc).__name__}"}
    privacy = st.get("privacy")
    if st.get("upload") in ("failed", "rejected"):
        # The video exists on the channel; never upload it again automatically.
        raise UncertainError(f"YouTube: video {out['id']} upload {st.get('upload')}")
    state = {"public": "published", "private": "private_locked"}.get(privacy, "uploaded")
    return {**out, "status": state, "privacy": privacy}


def youtube_privacy(settings: Settings, video_id: str) -> dict:
    """Read-only: the video's privacy, upload state and scheduled publish time."""
    token = youtube_token(settings)
    r = requests.get(YT_VIDEOS, params={"part": "status", "id": video_id}, timeout=30,
                     headers={"Authorization": f"Bearer {token}"})
    items = _check(settings, r, "YouTube status").get("items", [])
    if not items:
        return {}
    st = items[0]["status"]
    return {"privacy": st.get("privacyStatus"), "upload": st.get("uploadStatus"),
            "publish_at": st.get("publishAt")}


def youtube_status(settings: Settings, video_id: str) -> str:
    token = youtube_token(settings)
    r = requests.get(YT_VIDEOS, params={"part": "status", "id": video_id}, timeout=30,
                     headers={"Authorization": f"Bearer {token}"})
    items = _check(settings, r, "YouTube status").get("items", [])
    if not items:
        return "error"
    st = items[0]["status"]
    if st.get("uploadStatus") in ("failed", "rejected"):
        return "error"
    return "published" if st.get("privacyStatus") == "public" else "scheduled"


# --------------------------------------------------------------------------- Instagram
def _ig_user(settings: Settings) -> str:
    if settings.instagram_user_id:
        return settings.instagram_user_id
    r = requests.get(f"{IG_HOST}/{settings.instagram_api_version}/me", timeout=30,
                     params={"fields": "user_id,username", "access_token": settings.instagram_token})
    return str(_check(settings, r, "Instagram account")["user_id"])


def _direct_url(url: str) -> str:
    """GitHub release links redirect; give Instagram the final file URL."""
    try:
        r = requests.head(url, allow_redirects=True, timeout=30)
        return r.url if r.status_code < 300 else url
    except requests.RequestException:
        return url


def instagram_publish(settings: Settings, video_url: str, caption: str) -> dict:
    v = settings.instagram_api_version
    user = _ig_user(settings)
    tok = {"access_token": settings.instagram_token}
    r = requests.post(f"{IG_HOST}/{v}/{user}/media", timeout=60, data={
        **tok, "media_type": "REELS", "video_url": _direct_url(video_url), "caption": caption[:2200],
        "share_to_feed": "true"})
    container = _check(settings, r, "Instagram container")["id"]
    for _ in range(30):  # up to ~10 minutes of processing
        time.sleep(20)
        st = _check(settings, requests.get(f"{IG_HOST}/{v}/{container}", timeout=30,
                                           params={**tok, "fields": "status_code,status"}),
                    "Instagram container status")
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") in ("ERROR", "EXPIRED"):
            raise PlatformError(f"Instagram processing failed: {st.get('status')}")
    else:
        raise PlatformError("Instagram processing took longer than 10 minutes")
    try:
        r = requests.post(f"{IG_HOST}/{v}/{user}/media_publish", timeout=120,
                          data={**tok, "creation_id": container})
    except requests.RequestException as exc:
        raise UncertainError(_scrub(settings, f"Instagram publish interrupted: {exc}")) from exc
    if r.status_code >= 300:
        raise PlatformError(_scrub(settings, f"Instagram publish: HTTP {r.status_code} {r.text}"))
    media = r.json()["id"]
    link = None
    try:
        link = requests.get(f"{IG_HOST}/{v}/{media}", params={**tok, "fields": "permalink"},
                            timeout=30).json().get("permalink")
    except (requests.RequestException, ValueError):
        pass
    return {"id": media, "status": "published", "link": link}


def instagram_refresh(settings: Settings) -> tuple[str, int]:
    """Long-lived Instagram tokens last 60 days; this returns a fresh one."""
    r = requests.get(f"{IG_HOST}/refresh_access_token", timeout=30,
                     params={"grant_type": "ig_refresh_token", "access_token": settings.instagram_token})
    body = _check(settings, r, "Instagram token refresh")
    return body["access_token"], int(body.get("expires_in", 0))


# --------------------------------------------------------------------------- TikTok
def tiktok_status(settings: Settings, publish_id: str) -> str:
    tokens = tiktok_tokens(settings)
    h = {"Authorization": f"Bearer {tokens['access_token']}", "Content-Type": "application/json; charset=UTF-8"}
    st = requests.post(f"{TT_HOST}/v2/post/publish/status/fetch/", headers=h, timeout=30,
                       json={"publish_id": publish_id}).json().get("data", {})
    return {"PUBLISH_COMPLETE": "published", "FAILED": "error"}.get(st.get("status", ""), "scheduled")


def tiktok_tokens(settings: Settings) -> dict:
    r = requests.post(f"{TT_HOST}/v2/oauth/token/", timeout=30,
                      headers={"Content-Type": "application/x-www-form-urlencoded"},
                      data={"client_key": settings.tiktok_client_key, "client_secret": settings.tiktok_client_secret,
                            "grant_type": "refresh_token", "refresh_token": settings.tiktok_refresh_token})
    body = _check(settings, r, "TikTok token")
    if "access_token" not in body:
        raise PlatformError(f"TikTok token: {body.get('error')} {body.get('error_description', '')}"[:300])
    return body


def tiktok_publish(settings: Settings, path: Path, caption: str, duration_s: float) -> dict:
    tokens = tiktok_tokens(settings)
    h = {"Authorization": f"Bearer {tokens['access_token']}", "Content-Type": "application/json; charset=UTF-8"}
    info = requests.post(f"{TT_HOST}/v2/post/publish/creator_info/query/", headers=h, timeout=30)
    data = _check(settings, info, "TikTok creator info").get("data", {})
    options = data.get("privacy_level_options") or []
    want = settings.tiktok_privacy
    if want not in options:
        want = "SELF_ONLY" if "SELF_ONLY" in options else (options[0] if options else "SELF_ONLY")
    if data.get("max_video_post_duration_sec") and duration_s > data["max_video_post_duration_sec"]:
        raise PlatformError("TikTok: video is longer than this account may post")
    size = path.stat().st_size
    body = {
        "post_info": {"title": caption[:2200], "privacy_level": want, "disable_duet": False,
                      "disable_stitch": False, "disable_comment": False, "video_cover_timestamp_ms": 1000,
                      "brand_content_toggle": False, "brand_organic_toggle": False, "is_aigc": True},
        "source_info": {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": size, "total_chunk_count": 1},
    }
    r = requests.post(f"{TT_HOST}/v2/post/publish/video/init/", headers=h, json=body, timeout=60)
    init = _check(settings, r, "TikTok init")
    if init.get("error", {}).get("code") not in (None, "ok"):
        raise PlatformError(f"TikTok init: {init['error'].get('code')} {init['error'].get('message', '')}"[:300])
    publish_id, upload_url = init["data"]["publish_id"], init["data"]["upload_url"]
    try:
        with path.open("rb") as f:
            up = requests.put(upload_url, data=f, timeout=900, headers={
                "Content-Type": "video/mp4", "Content-Length": str(size),
                "Content-Range": f"bytes 0-{size - 1}/{size}"})
    except requests.RequestException as exc:
        raise UncertainError(f"TikTok upload interrupted: {exc}"[:300]) from exc
    if up.status_code >= 300:
        raise UncertainError(f"TikTok upload: HTTP {up.status_code}")
    status = "scheduled"
    for _ in range(20):
        time.sleep(15)
        st = requests.post(f"{TT_HOST}/v2/post/publish/status/fetch/", headers=h, timeout=30,
                           json={"publish_id": publish_id}).json().get("data", {})
        if st.get("status") == "PUBLISH_COMPLETE":
            status = "published"
            break
        if st.get("status") == "FAILED":  # TikTok rejected it: nothing was posted, safe to retry
            raise PlatformError(f"TikTok processing failed: {st.get('fail_reason')}")
    return {"id": publish_id, "status": status, "link": None, "privacy": want,
            "new_refresh_token": tokens.get("refresh_token")}
