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


def _keep_old(s: Settings, asset: dict) -> None:
    """Rename an older asset to a dated name instead of losing or overwriting it."""
    from datetime import datetime, timezone
    stamp = (asset.get("created_at") or datetime.now(timezone.utc).isoformat())[:19].replace(":", "").replace("-", "")
    stem, dot, ext = asset["name"].rpartition(".")
    new = f"{stem}-eski-{stamp}.{ext}" if dot else f"{asset['name']}-eski-{stamp}"
    r = requests.patch(f"{API}/repos/{s.github_repo}/releases/assets/{asset['id']}", headers=_headers(s),
                       json={"name": new}, timeout=30)
    if r.status_code >= 300:
        raise StorageError(f"cannot keep old copy of {asset['name']}: {r.status_code}")


def publish_file(s: Settings, path: Path, name: str, content_type: str = "video/mp4") -> str:
    """Upload a file. Same name + same size = already there, reuse it. Same name but a
    different file (e.g. a re-render) = the old one is kept under a dated name and
    the new one is uploaded. Nothing is ever deleted."""
    rel = _release(s)
    for a in rel.get("assets", []):
        if a["name"] == name:
            if a.get("size") == path.stat().st_size:
                return a["browser_download_url"]
            _keep_old(s, a)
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
            for extra, ctype in (("delivery.md", "text/markdown"), ("subtitles.srt", "application/x-subrip"),
                                 ("voice.wav", "audio/wav"), ("mix.wav", "audio/wav")):
                if (folder / extra).exists():
                    publish_file(s, folder / extra, f"{v['id']}-{extra}", ctype)
            ledger.update_video(v["id"], public_url=url)
            done.append(url)
        except StorageError as exc:
            ledger.log("error", f"archive failed: {exc}", v["id"])
    return done


def store_run_log(s: Settings, ledger) -> list[str]:
    """Keep this run's report, event log and cost records next to the videos."""
    import json
    import os
    from datetime import datetime, timezone

    from . import report
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    run = os.environ.get("GITHUB_RUN_ID", "local")
    folder = s.data_dir / "run-logs"
    folder.mkdir(parents=True, exist_ok=True)
    rep = folder / f"run-{stamp}-{run}-rapor.md"
    rep.write_text(report.daily(s, ledger), encoding="utf-8")
    log = folder / f"run-{stamp}-{run}-kayit.json"
    log.write_text(json.dumps({
        "events": [dict(r) for r in ledger.conn.execute("SELECT * FROM events ORDER BY id")],
        "costs": [dict(r) for r in ledger.conn.execute("SELECT * FROM costs ORDER BY id")],
        "videos": [{k: r[k] for k in ("id", "status", "topic", "duration_s", "qc_report", "public_url")}
                   for r in ledger.conn.execute("SELECT * FROM videos ORDER BY created_at")],
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    return [publish_file(s, rep, rep.name, "text/markdown"), publish_file(s, log, log.name, "application/json")]
