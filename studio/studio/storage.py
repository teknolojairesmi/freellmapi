"""Public hosting for finished videos.

Metricool cannot take file uploads through the API; it downloads the video from
a public, non-expiring URL. The default host is a GitHub Release on this
repository (free, permanent links). Nothing is ever deleted here.
"""
from __future__ import annotations

from pathlib import Path

import requests

from .config import Settings

API = "https://api.github.com"


class StorageError(RuntimeError):
    pass


def _headers(s: Settings) -> dict:
    if not s.github_token:
        raise StorageError("GITHUB_TOKEN is not set; cannot upload the video for Metricool")
    return {"Authorization": f"Bearer {s.github_token}", "Accept": "application/vnd.github+json"}


def _release(s: Settings) -> dict:
    h = _headers(s)
    r = requests.get(f"{API}/repos/{s.github_repo}/releases/tags/{s.media_release_tag}", headers=h, timeout=30)
    if r.status_code == 200:
        return r.json()
    r = requests.post(f"{API}/repos/{s.github_repo}/releases", headers=h, timeout=30, json={
        "tag_name": s.media_release_tag, "name": f"Studio media ({s.media_release_tag})",
        "body": "Studio video files (tests and finals). Do not delete.", "prerelease": True,
    })
    if r.status_code >= 300:
        raise StorageError(f"cannot create release: {r.status_code} {r.text[:300]}")
    return r.json()


def publish_file(s: Settings, path: Path, name: str, content_type: str = "video/mp4") -> str:
    """Upload once; if an asset with that name exists, reuse its URL."""
    rel = _release(s)
    for a in rel.get("assets", []):
        if a["name"] == name:
            return a["browser_download_url"]
    upload = rel["upload_url"].split("{")[0]
    with path.open("rb") as f:
        r = requests.post(upload, params={"name": name}, data=f, timeout=600,
                          headers={**_headers(s), "Content-Type": content_type})
    if r.status_code >= 300:
        raise StorageError(f"upload failed: {r.status_code} {r.text[:300]}")
    return r.json()["browser_download_url"]


def archive_all(s: Settings, ledger) -> list[str]:
    """Upload every finished video (and its cover) that has no public URL yet.

    Keeps a permanent copy of every video, published or not, so nothing is lost
    when the CI runner is discarded.
    """
    done = []
    for v in ledger.videos():
        if v["public_url"] or not v["video_path"] or not Path(v["video_path"]).exists():
            continue
        try:
            url = publish_file(s, Path(v["video_path"]), f"{v['id']}.mp4")
            if v["cover_path"] and Path(v["cover_path"]).exists():
                publish_file(s, Path(v["cover_path"]), f"{v['id']}.jpg", "image/jpeg")
            folder = Path(v["video_path"]).parent
            for extra, ctype in (("delivery.md", "text/markdown"), ("subtitles.srt", "application/x-subrip")):
                if (folder / extra).exists():
                    publish_file(s, folder / extra, f"{v['id']}-{extra}", ctype)
            ledger.update_video(v["id"], public_url=url)
            done.append(url)
        except StorageError as exc:
            ledger.log("error", f"archive failed: {exc}", v["id"])
    return done
