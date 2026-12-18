"""Minimal client for Metricool's official REST API.

Auth: X-Mc-Auth header with the account's API token, plus userId/blogId query
parameters (Account settings > API, Advanced/Custom plans). No social network
passwords are ever involved: the networks are connected inside Metricool via
their own OAuth flows.
"""
from __future__ import annotations

import time
from typing import Any

import requests

from .config import Settings

BASE = "https://app.metricool.com/api"


class MetricoolError(RuntimeError):
    pass


class Metricool:
    def __init__(self, token: str, user_id: str, blog_id: str | None, timeout: int = 60):
        self.token, self.user_id, self.blog_id, self.timeout = token, user_id, blog_id, timeout
        self.session = requests.Session()
        self.session.headers.update({"X-Mc-Auth": token, "Content-Type": "application/json",
                                     "Accept": "application/json"})

    @classmethod
    def from_settings(cls, s: Settings) -> "Metricool":
        if not (s.metricool_token and s.metricool_user_id):
            raise MetricoolError("METRICOOL_USER_TOKEN and METRICOOL_USER_ID are not set")
        return cls(s.metricool_token, s.metricool_user_id, s.metricool_blog_id)

    def _params(self, extra: dict | None = None, blog: bool = True) -> dict:
        p = {"userId": self.user_id, "integrationSource": "TEKNOLOJAI-STUDIO"}
        if blog:
            if not self.blog_id:
                raise MetricoolError("METRICOOL_BLOG_ID is not set (run: python -m studio brands)")
            p["blogId"] = self.blog_id
        p.update(extra or {})
        return p

    def _req(self, method: str, path: str, *, params: dict, json: Any = None, retries: int = 3) -> Any:
        url = BASE + path
        last = ""
        for attempt in range(retries):
            try:
                r = self.session.request(method, url, params=params, json=json, timeout=self.timeout)
            except requests.RequestException as exc:
                last = str(exc)
            else:
                if r.status_code < 400:
                    return r.json() if r.content else {}
                last = f"HTTP {r.status_code}: {r.text[:500]}"
                if r.status_code in (400, 401, 403, 404, 422):
                    break  # not transient: do not retry
            time.sleep(2 ** attempt * 3)
        raise MetricoolError(last)

    # -- endpoints -------------------------------------------------------------
    def brands(self) -> Any:
        return self._req("GET", "/v2/settings/brands", params=self._params(blog=False))

    def schedule(self, payload: dict) -> Any:
        return self._req("POST", "/v2/scheduler/posts", params=self._params(), json=payload, retries=2)

    def get_post(self, post_id: str) -> Any:
        return self._req("GET", f"/v2/scheduler/posts/{post_id}", params=self._params())

    def list_posts(self, start: str, end: str, timezone: str) -> Any:
        return self._req("GET", "/v2/scheduler/posts", params=self._params(
            {"start": f"{start}T00:00:00", "end": f"{end}T23:59:59", "timezone": timezone}))


def build_payload(platform: str, text: str, media_url: str, when_local: str, timezone: str,
                  script: dict, engine: str, private_test: bool = False) -> dict:
    """One Metricool post for exactly one network, so each platform gets its own text."""
    caps = script["captions"]
    payload: dict[str, Any] = {
        "publicationDate": {"dateTime": when_local, "timezone": timezone},
        "text": text,
        "providers": [{"network": platform}],
        "autoPublish": True,  # without this IG/TikTok fall back to manual phone confirmation
        "draft": False,
        "media": [media_url],
        "saveExternalMediaFiles": True,
        "shortener": False,
    }
    if platform == "instagram":
        payload["instagramData"] = {"type": "REEL", "showReelOnFeed": True}
    elif platform == "youtube":
        yt = caps["youtube"]
        payload["youtubeData"] = {
            "title": yt["title"][:100],
            "type": "short",
            "privacy": "private" if private_test else "public",
            "tags": yt.get("tags", [])[:15],
            "category": "SCIENCE_TECHNOLOGY" if engine == "tech" else "COMEDY",
            "madeForKids": False,
        }
    elif platform == "facebook":
        payload["facebookData"] = {"type": "REEL"}
    elif platform == "tiktok":
        payload["tiktokData"] = {
            "privacyOption": "SELF_ONLY" if private_test else "PUBLIC_TO_EVERYONE",
            "disableComment": False, "disableDuet": False, "disableStitch": False,
            "commercialContentThirdParty": False, "commercialContentOwnBrand": False,
            "autoAddMusic": False,
        }
    return payload


def parse_post(resp: Any) -> dict:
    """Pull id, status and public link out of a Metricool post response."""
    data = resp.get("data", resp) if isinstance(resp, dict) else {}
    if isinstance(data, list):
        data = data[0] if data else {}
    out = {"id": str(data.get("id") or data.get("uuid") or ""), "status": None, "link": None, "detail": None}
    for p in data.get("providers", []) or []:
        out["status"] = p.get("status") or out["status"]
        out["link"] = p.get("publicUrl") or out["link"]
        out["detail"] = p.get("detailedStatus") or out["detail"]
    return out
