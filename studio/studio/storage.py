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


# Suggested publish times (Istanbul) for the day's 5 stocked videos, in order.
# The user publishes by hand; these keep the earlier 12/16/20/21 plan plus 18:00.
SUGGESTED_TIMES = ("12:00", "16:00", "18:00", "20:00", "21:00")


def suggested_time(s: Settings, ledger, video_id: str) -> str:
    """The video's publish time: fixed once it is stocked, otherwise the next free slot.

    The time is saved with the video when it is stocked, so the share file and the
    daily list always agree, and failed, rejected or not-yet-uploaded videos never
    take a slot.
    """
    import json
    v = ledger.get_video(video_id)
    if v is not None:
        saved = json.loads(v["script_json"] or "{}").get("stock_time")
        if saved:
            return saved
    stocked = [o["id"] for o in ledger.videos_created_on(video_id[:8]) if o["status"] == "stocked"]
    # A stocked video without a saved time keeps its own position; a new one takes the next slot.
    i = stocked.index(video_id) if video_id in stocked else len(stocked)
    return SUGGESTED_TIMES[i % len(SUGGESTED_TIMES)]   # a second batch the same day starts again at 12:00


def _share_text(script: dict, when: str = "") -> str:
    """Ready-to-paste title, description and hashtags for each platform."""
    from .script import render_caption
    caps = script.get("captions", {})
    yt = caps.get("youtube", {})
    head = [f"Önerilen yayın saati: {when} (İstanbul)", ""] if when else []
    parts = head + ["YOUTUBE SHORTS", f"Başlık: {yt.get('title', '').strip()}", "",
             "Açıklama:", render_caption("youtube", yt), ""]
    if yt.get("tags"):
        parts += ["Etiketler (YouTube Studio > Etiketler): " + ", ".join(yt["tags"]), ""]
    for pl, label in (("instagram", "INSTAGRAM REELS"), ("tiktok", "TIKTOK")):
        if pl in caps:
            parts += [label, render_caption(pl, caps[pl]), ""]
    return "\n".join(parts).strip() + "\n"


def stock_videos(s: Settings, ledger) -> dict:
    """Stock every QC-passed video whose title and texts meet the rules.

    Writes <id>-paylasim.txt (title, description, hashtags ready to paste) next
    to the archived MP4 and a daily list stok-<day>.md with download links.
    A video whose title breaks the rules is marked "rejected" and not stocked.
    Nothing is posted anywhere: the user publishes by hand.
    """
    import json
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from .script import packaging_problems
    out = {"stocked": [], "rejected": []}
    # Reject first, so the suggested times are counted among the videos that stay.
    for v in ledger.videos("qc_passed"):
        problems = packaging_problems(json.loads(v["script_json"]))
        if problems:
            ledger.update_video(v["id"], status="rejected")
            ledger.log("warn", "stoklanmadı (başlık/açıklama/hashtag kuralı): " + "; ".join(problems), v["id"])
            out["rejected"].append(v["id"])
    for v in ledger.videos("qc_passed"):
        if not v["public_url"]:
            continue   # the MP4 is not archived yet; the next run stocks it
        script = json.loads(v["script_json"])
        folder = Path(v["video_path"]).parent if v["video_path"] else s.data_dir
        share = folder / "paylasim.txt"
        try:
            folder.mkdir(parents=True, exist_ok=True)
            when = suggested_time(s, ledger, v["id"])
            share.write_text(_share_text(script, when), encoding="utf-8")
            publish_file(s, share, f"{v['id']}-paylasim.txt", "text/plain")
        except (StorageError, OSError) as exc:
            ledger.log("error", f"stok dosyası yüklenemedi: {exc}", v["id"])
            continue
        script["stock_time"] = when
        ledger.update_video(v["id"], status="stocked", script_json=json.dumps(script, ensure_ascii=False))
        ledger.log("info", "stoklandı (yayın kullanıcıda)", v["id"])
        out["stocked"].append(v["id"])

    day = datetime.now(ZoneInfo(s.timezone)).strftime("%Y%m%d")
    todays = [v for v in ledger.videos_created_on(day) if v["status"] in ("stocked", "rejected", "failed", "qc_failed")]
    if todays:
        lines = [f"# Stok listesi {day[:4]}-{day[4:6]}-{day[6:]}", "",
                 "Videolar otomatik yayınlanmaz. İndirip YouTube Shorts'a kendiniz yükleyin;",
                 "başlık, açıklama ve hashtagler her videonun paylaşım dosyasında hazır.", ""]
        for i, v in enumerate(todays, 1):
            sc = json.loads(v["script_json"])
            title = sc.get("captions", {}).get("youtube", {}).get("title", "")
            when = suggested_time(s, ledger, v["id"]) if v["status"] == "stocked" else "—"
            lines.append(f"## {i}. {when} · {title or v['topic']}")
            if v["status"] == "stocked":
                base = v["public_url"].rsplit("/", 1)[0]
                lines += [f"- Video: {v['public_url']}", f"- Paylaşım metni: {base}/{v['id']}-paylasim.txt",
                          f"- Süre: {(v['duration_s'] or 0):.0f} sn, kalite kontrolü: geçti", ""]
            else:
                lines += [f"- Durum: stoklanmadı ({v['status']})", ""]
        idx = s.data_dir / f"stok-{day}.md"
        try:
            idx.write_text("\n".join(lines), encoding="utf-8")
            publish_file(s, idx, idx.name, "text/markdown")
        except (StorageError, OSError) as exc:
            ledger.log("error", f"stok listesi yüklenemedi: {exc}")
    return out
