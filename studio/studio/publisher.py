"""Approval gate, slot planning, Metricool scheduling and status sync.

Safety rules enforced here:
- A video is only sent if the user approved it, or if automatic mode was
  switched on by the user (ledger flag) AND STUDIO_AUTO_PUBLISH=true.
- (video, platform) is claimed in the ledger before calling Metricool, so a
  retry or a second run can never publish the same video twice.
- Failures are recorded and reported; videos are never deleted.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from . import gh_secrets, platforms, storage
from .config import Settings
from .db import Ledger
from .metricool import Metricool, MetricoolError, build_payload, parse_post
from .script import render_caption, title_problems

# Fixed daily publishing times (Europe/Istanbul by default). Since 2026-12-18
# only Motor B (technology) runs: 4 videos a day at 12:00, 16:00, 20:00, 21:00.
ENGINE_SLOTS = {"comedy": [], "tech": ["12:00", "16:00", "20:00", "21:00"]}
MIN_LEAD = timedelta(minutes=20)
# A failed platform post is retried at most this many times in total, then it
# is left as an error in the report (never reported as published).
MAX_ATTEMPTS = 3


def approve(ledger: Ledger, video_id: str, who: str) -> None:
    v = ledger.get_video(video_id)
    if not v:
        raise ValueError(f"unknown video {video_id}")
    if v["status"] != "qc_passed":
        raise ValueError(f"video is '{v['status']}', only qc_passed videos can be approved")
    ledger.update_video(video_id, status="approved", approved_by=who,
                        approved_at=datetime.utcnow().replace(microsecond=0).isoformat())
    ledger.log("info", f"approved by {who}", video_id)


def auto_mode(settings: Settings, ledger: Ledger) -> bool:
    return settings.auto_publish and ledger.get_setting("auto_publish_approved_by_user") == "yes"


def next_slot(settings: Settings, ledger: Ledger, engine: str = "tech") -> str:
    """Next free daily slot of this engine (one video per slot)."""
    tz = ZoneInfo(settings.timezone)
    now = datetime.now(tz)
    taken = {r["scheduled_for"] for r in ledger.posts() if r["scheduled_for"]}
    for day in range(0, 14):
        d = (now + timedelta(days=day)).date()
        for hm in ENGINE_SLOTS[engine]:
            h, m = map(int, hm.split(":"))
            dt = datetime(d.year, d.month, d.day, h, m, tzinfo=tz)
            key = dt.strftime("%Y-%m-%dT%H:%M:%S")
            if dt - now >= MIN_LEAD and key not in taken:
                return key
    raise RuntimeError(f"no free publishing slot for engine '{engine}' in the next 14 days")


def _still_ahead(settings: Settings, when: str | None) -> bool:
    if not when:
        return False
    tz = ZoneInfo(settings.timezone)
    return datetime.fromisoformat(when).replace(tzinfo=tz) - datetime.now(tz) >= MIN_LEAD


def retry_slot(settings: Settings) -> str:
    """When a post failed on one platform: try again soon, not on a new day."""
    now = datetime.now(ZoneInfo(settings.timezone))
    return (now + MIN_LEAD + timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%S")


def posts_this_month(settings: Settings, ledger: Ledger) -> int:
    """Posts that used the Metricool monthly allowance (sent, not dry runs or failures)."""
    month = datetime.now(ZoneInfo(settings.timezone)).strftime("%Y-%m")
    row = ledger.conn.execute(
        "SELECT COUNT(*) AS n FROM posts WHERE metricool_post_id IS NOT NULL AND substr(created_at,1,7)=?",
        (month,)).fetchone()
    return int(row["n"])


def budget_left(settings: Settings, ledger: Ledger) -> int:
    return max(settings.monthly_post_limit - posts_this_month(settings, ledger), 0)


def _queued(ledger: Ledger, video_id: str, reason: str) -> dict:
    """Keep the video safely in the queue (never deleted, never shown as published)."""
    ledger.log("warn", f"yayın sıraya alındı: {reason}", video_id)
    return {"video_id": video_id, "queued": reason, "platforms": {}}


def publish_video(settings: Settings, ledger: Ledger, video_id: str, private_test: bool = False,
                  when: str | None = None) -> dict:
    if settings.publisher == "none":
        raise RuntimeError("publishing is switched off (STUDIO_PUBLISHER=none): videos are stocked, not posted")
    if settings.publisher == "direct":
        return _publish_direct(settings, ledger, video_id, when)
    return _publish_metricool(settings, ledger, video_id, private_test, when)


# ---------------------------------------------------------------------------
# Direct publishing through the platforms' official APIs (default since 2026-12-18)
# ---------------------------------------------------------------------------
# Row states: queued (waiting for its slot) -> scheduled (YouTube holds it until
# publishAt, or TikTok is still processing) -> published; error (failed before
# anything went out, retried up to MAX_ATTEMPTS) -> gave_up; uncertain (the
# publish call may have gone through: never retried automatically, the report
# asks the user to look, so a video can never be posted twice).
# Every platform is sent at its slot by run_due. YouTube is uploaded as PUBLIC
# at the slot and its privacy is read back (user decision 2026-12-19).
SCHEDULED_AT_UPLOAD: set[str] = set()
DONE_STATES = ("scheduled", "published", "uncertain", "gave_up")


def _local_file(settings: Settings, v) -> Path:
    if v["video_path"] and Path(v["video_path"]).exists():
        return Path(v["video_path"])
    if not v["public_url"]:
        raise platforms.PlatformError("video file is not on this runner and has no archived copy yet")
    import requests
    dst = settings.data_dir / "cache" / f"{v['id']}.mp4"
    dst.parent.mkdir(parents=True, exist_ok=True)
    if not dst.exists():
        with requests.get(v["public_url"], stream=True, timeout=300) as r:
            if r.status_code != 200:
                raise platforms.PlatformError(f"cannot download archived video: HTTP {r.status_code}")
            with dst.open("wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
    return dst


def _public_url(settings: Settings, ledger: Ledger, v) -> str:
    if v["public_url"]:
        return v["public_url"]
    url = storage.publish_file(settings, Path(v["video_path"]), f"{v['id']}.mp4")
    ledger.update_video(v["id"], public_url=url)
    return url


def _send(settings: Settings, ledger: Ledger, video_id: str, platform: str) -> str:
    """Make one real publish call for a claimed row and record the outcome."""
    v = ledger.get_video(video_id)
    row = ledger.get_post(video_id, platform)
    script = json.loads(v["script_json"])
    cap = script["captions"][platform]
    attempts = row["attempts"] + 1
    ledger.update_post(video_id, platform, status="pending", attempts=attempts)
    try:
        if platform == "youtube":
            bad = title_problems(cap.get("title", ""))
            if bad:
                # Never publish with a wrong, empty or placeholder title.
                raise platforms.PlatformError("YouTube başlığı uygun değil: " + "; ".join(bad))
            out = platforms.youtube_publish(settings, _local_file(settings, v), cap, row["caption"])
        elif platform == "instagram":
            out = platforms.instagram_publish(settings, _public_url(settings, ledger, v), row["caption"])
        elif platform == "tiktok":
            out = platforms.tiktok_publish(settings, _local_file(settings, v), row["caption"], v["duration_s"] or 60)
            _keep_tiktok_token(settings, ledger, out.pop("new_refresh_token", None))
        else:
            raise platforms.PlatformError(f"unknown platform {platform}")
    except platforms.UncertainError as exc:
        ledger.update_post(video_id, platform, status="uncertain", last_error=str(exc)[:1000])
        ledger.log("error", f"{platform}: sonuç belirsiz, otomatik tekrar YOK (çift gönderi riski): {exc}", video_id)
        return "uncertain"
    except (platforms.PlatformError, storage.StorageError, OSError) as exc:
        status = "gave_up" if attempts >= MAX_ATTEMPTS else "error"
        ledger.update_post(video_id, platform, status=status, last_error=str(exc)[:1000])
        ledger.log("error", f"{platform} yayın hatası (deneme {attempts}/{MAX_ATTEMPTS}): {exc}", video_id)
        return status
    ledger.update_post(video_id, platform, status=out["status"], metricool_post_id=out["id"],
                       public_link=out.get("link"), detailed_status=out.get("privacy") or out["status"],
                       last_error=None)
    ledger.log("info", f"{platform}: {out['status']}", video_id, {"id": out["id"]})
    return out["status"]


def _refresh_video_status(settings: Settings, ledger: Ledger, video_id: str) -> None:
    rows = [ledger.get_post(video_id, pl) for pl in settings.platforms]
    rows = [r for r in rows if r]
    if rows and all(r["status"] == "published" for r in rows) and len(rows) == len(settings.platforms):
        ledger.update_video(video_id, status="published")
    elif rows:
        ledger.update_video(video_id, status="scheduled")


def _publish_direct(settings: Settings, ledger: Ledger, video_id: str, when: str | None = None) -> dict:
    v = ledger.get_video(video_id)
    if settings.engine and v["engine"] != settings.engine:
        raise ValueError(f"{video_id} belongs to engine '{v['engine']}', this run is '{settings.engine}'")
    script = json.loads(v["script_json"])
    result: dict = {"video_id": video_id, "platforms": {}}
    ready = [pl for pl in settings.platforms if platforms.configured(settings, pl)]
    if not ready and not settings.dry_run:
        return _queued(ledger, video_id, "hiçbir platformun resmî API bağlantısı yok")
    for platform in settings.platforms:
        existing = ledger.get_post(video_id, platform)
        if existing:
            result["platforms"][platform] = f"already {existing['status']}"
            continue
        if platform not in script["captions"]:
            ledger.log("warn", f"{platform}: no caption in script, not posted", video_id)
            result["platforms"][platform] = "skipped (no caption)"
            continue
        if platform not in ready and not settings.dry_run:
            result["platforms"][platform] = "waiting (no API connection yet)"
            continue
        when = when or next_slot(settings, ledger, v["engine"])
        caption = render_caption(platform, script["captions"][platform])
        if not ledger.claim_post(video_id, platform, caption, when):
            result["platforms"][platform] = "skipped (duplicate)"
            continue
        if settings.dry_run:
            ledger.update_post(video_id, platform, status="dry_run")
            result["platforms"][platform] = f"dry_run {when}"
            continue
        ledger.update_post(video_id, platform, status="queued")
        if platform in SCHEDULED_AT_UPLOAD:
            result["platforms"][platform] = f"{_send(settings, ledger, video_id, platform)} {when}"
        else:
            result["platforms"][platform] = f"queued for {when}"
    if not settings.dry_run:
        _refresh_video_status(settings, ledger, video_id)
    return result


def run_due(settings: Settings, ledger: Ledger, grace: timedelta = timedelta(minutes=3)) -> list[dict]:
    """Publish every claimed post whose slot time has come (run at 12, 16, 20, 21)."""
    tz = ZoneInfo(settings.timezone)
    now = datetime.now(tz)
    out = []
    for p in ledger.posts():
        if p["status"] not in ("queued", "error") or not p["scheduled_for"]:
            continue
        if settings.engine:
            v = ledger.get_video(p["video_id"])
            if not v or v["engine"] != settings.engine:
                continue
        if datetime.fromisoformat(p["scheduled_for"]).replace(tzinfo=tz) > now + grace:
            continue
        if not platforms.configured(settings, p["platform"]):
            continue
        if p["status"] == "error" and p["attempts"] >= MAX_ATTEMPTS:
            ledger.update_post(p["video_id"], p["platform"], status="gave_up")
            continue
        status = _send(settings, ledger, p["video_id"], p["platform"])
        _refresh_video_status(settings, ledger, p["video_id"])
        out.append({"video_id": p["video_id"], "platform": p["platform"], "status": status})
    return out


def _keep_tiktok_token(settings: Settings, ledger: Ledger, new_token: str | None) -> None:
    if not new_token or new_token == settings.tiktok_refresh_token:
        return
    try:
        gh_secrets.store(settings, "TIKTOK_REFRESH_TOKEN", new_token)
        settings.tiktok_refresh_token = new_token
        ledger.log("info", "TikTok yenileme anahtarı GitHub secret'ına kaydedildi")
    except gh_secrets.SecretStoreError as exc:
        ledger.log("error", f"TikTok yeni yenileme anahtarı verdi ama kaydedilemedi: {exc}")


def maintain_tokens(settings: Settings, ledger: Ledger) -> list[str]:
    """Renew the Instagram token weekly (it expires after 60 days)."""
    notes = []
    if settings.instagram_token:
        last = ledger.get_setting("ig_token_renewed_at") or ledger.get_setting("ig_token_seen_at")
        today = datetime.now(ZoneInfo(settings.timezone)).date()
        if not last:
            ledger.set_setting("ig_token_seen_at", today.isoformat())
            last = today.isoformat()
        age = (today - datetime.fromisoformat(last).date()).days
        if age >= 7 and gh_secrets.available(settings):
            try:
                token, _ = platforms.instagram_refresh(settings)
                gh_secrets.store(settings, "INSTAGRAM_ACCESS_TOKEN", token)
                settings.instagram_token = token
                ledger.set_setting("ig_token_renewed_at", today.isoformat())
                notes.append("Instagram anahtarı yenilendi")
            except (platforms.PlatformError, gh_secrets.SecretStoreError) as exc:
                ledger.log("error", f"Instagram anahtarı yenilenemedi: {exc}")
        elif age >= 50:
            ledger.log("error", f"Instagram anahtarı {age} günlük; 60. günde geçersiz olur, yenilenmeli")
    return notes


def _publish_metricool(settings: Settings, ledger: Ledger, video_id: str, private_test: bool = False,
                       when: str | None = None) -> dict:
    v = ledger.get_video(video_id)
    script = json.loads(v["script_json"])
    result: dict = {"video_id": video_id, "platforms": {}}
    if not settings.dry_run:
        if not (settings.metricool_token and settings.metricool_user_id):
            return _queued(ledger, video_id, "Metricool yayın bağlantısı yok")
        need = sum(1 for pl in settings.platforms
                   if not ((r := ledger.get_post(video_id, pl)) and r["status"] in ("scheduled", "published")))
        if need > budget_left(settings, ledger):
            if ledger.get_setting("limit_warned_month") != datetime.now().strftime("%Y-%m"):
                ledger.set_setting("limit_warned_month", datetime.now().strftime("%Y-%m"))
                ledger.log("error", f"Metricool ücretsiz aylık gönderi limiti doldu "
                                    f"({settings.monthly_post_limit}); videolar sırada bekliyor, ücretli işlem yok")
            return _queued(ledger, video_id, f"ücretsiz aylık limit ({settings.monthly_post_limit}) doldu")

    if settings.dry_run and not v["public_url"]:
        url = f"https://example.invalid/dry-run/{video_id}.mp4"  # nothing uploaded in a dry run
    elif not v["public_url"]:
        url = storage.publish_file(settings, Path(v["video_path"]), f"{video_id}.mp4")
        ledger.update_video(video_id, public_url=url)
        ledger.log("info", "uploaded for Metricool", video_id, {"url": url})
    else:
        url = v["public_url"]

    if settings.engine and v["engine"] != settings.engine:
        raise ValueError(f"{video_id} belongs to engine '{v['engine']}', this run is '{settings.engine}'")
    when = when or next_slot(settings, ledger, v["engine"])
    client = None if settings.dry_run else Metricool.from_settings(settings)
    ok_all = True
    for platform in settings.platforms:
        if platform not in script["captions"]:
            result["platforms"][platform] = "skipped (no caption for this platform)"
            ledger.log("warn", f"{platform}: no caption in script, not posted", video_id)
            continue
        caption = render_caption(platform, script["captions"][platform])
        existing = ledger.get_post(video_id, platform)
        if existing and existing["status"] in ("scheduled", "published", "pending"):
            result["platforms"][platform] = f"skipped (already {existing['status']})"
            continue
        if existing and existing["status"] in ("error", "gave_up") and existing["attempts"] >= MAX_ATTEMPTS:
            if existing["status"] != "gave_up":
                ledger.update_post(video_id, platform, status="gave_up")
                ledger.log("error", f"{platform}: {MAX_ATTEMPTS} denemede yayınlanamadı, bırakıldı", video_id)
            result["platforms"][platform] = f"gave up after {existing['attempts']} attempts"
            continue
        if existing:  # previous error or dry run: reuse the same row, never a new one
            post_when = when
            if existing["status"] == "error":
                post_when = existing["scheduled_for"] if _still_ahead(settings, existing["scheduled_for"]) \
                    else retry_slot(settings)
            ledger.update_post(video_id, platform, status="pending", scheduled_for=post_when)
        elif not ledger.claim_post(video_id, platform, caption, when):
            result["platforms"][platform] = "skipped (duplicate)"
            continue
        post_when = ledger.get_post(video_id, platform)["scheduled_for"] or when
        payload = build_payload(platform, caption, url, post_when, settings.timezone, script, v["engine"],
                                private_test)
        attempts = (existing["attempts"] if existing else 0) + 1
        if settings.dry_run:
            ledger.update_post(video_id, platform, status="dry_run", attempts=attempts,
                               detailed_status=json.dumps(payload, ensure_ascii=False)[:4000])
            result["platforms"][platform] = "dry_run"
            continue
        try:
            resp = client.schedule(payload)
            info = parse_post(resp)
            ledger.update_post(video_id, platform, status="scheduled", metricool_post_id=info["id"],
                               detailed_status=info["status"], attempts=attempts, last_error=None)
            result["platforms"][platform] = f"scheduled {post_when} (id {info['id']})"
        except MetricoolError as exc:
            ok_all = False
            ledger.update_post(video_id, platform, status="error", attempts=attempts, last_error=str(exc)[:1000])
            ledger.log("error", f"{platform} scheduling failed: {exc}", video_id)
            result["platforms"][platform] = f"ERROR: {exc}"
    if ok_all and not settings.dry_run:
        ledger.update_video(video_id, status="scheduled")
    return result


def publish_ready(settings: Settings, ledger: Ledger, video_id: str | None = None,
                  private_test: bool = False) -> list[dict]:
    if settings.publisher == "none":
        return []   # stock-only mode: the user publishes by hand
    if video_id:
        v = ledger.get_video(video_id)
        if not v:
            raise ValueError(f"{video_id} is not in this engine's ledger ({settings.db_path.name})")
        if v["status"] not in ("approved", "scheduled") and not (auto_mode(settings, ledger) and v["status"] == "qc_passed"):
            raise ValueError(f"{video_id} is '{v['status']}'; it needs user approval first")
        return [publish_video(settings, ledger, video_id, private_test)]
    todo = list(ledger.videos("approved"))
    if auto_mode(settings, ledger):
        todo += list(ledger.videos("qc_passed"))
    # Videos already scheduled whose post failed on some platform: controlled retry
    # (Metricool path; the direct path retries in run_due).
    for v in (ledger.videos("scheduled") if settings.publisher == "metricool" else []):
        rows = [ledger.get_post(v["id"], pl) for pl in settings.platforms]
        if any(r and r["status"] == "error" for r in rows):
            todo.append(v)
    if settings.engine:
        todo = [v for v in todo if v["engine"] == settings.engine]
    return [publish_video(settings, ledger, v["id"], private_test) for v in todo]


def sync_status(settings: Settings, ledger: Ledger) -> list[dict]:
    if settings.publisher == "direct":
        return _sync_direct(settings, ledger)
    client = Metricool.from_settings(settings)
    out = []
    for p in ledger.posts("scheduled"):
        if not p["metricool_post_id"]:
            continue
        try:
            info = parse_post(client.get_post(p["metricool_post_id"]))
        except MetricoolError as exc:
            ledger.log("warn", f"status check failed: {exc}", p["video_id"])
            continue
        status = {"PUBLISHED": "published", "ERROR": "error"}.get(info["status"] or "", "scheduled")
        ledger.update_post(p["video_id"], p["platform"], status=status, detailed_status=info["detail"] or info["status"],
                           public_link=info["link"])
        if status == "error":
            ledger.log("error", f"{p['platform']} publish failed: {info['detail']}", p["video_id"])
        out.append({"video_id": p["video_id"], "platform": p["platform"], "status": status, "link": info["link"]})
    for v in ledger.videos("scheduled"):
        rows = [ledger.get_post(v["id"], pl) for pl in settings.platforms]
        rows = [r for r in rows if r]
        if rows and all(r["status"] == "published" for r in rows):
            ledger.update_video(v["id"], status="published")
    return out


def _sync_direct(settings: Settings, ledger: Ledger) -> list[dict]:
    out = []
    rows = list(ledger.posts("scheduled")) + list(ledger.posts("uploaded")) + list(ledger.posts("private_locked"))
    for p in rows:
        if not p["metricool_post_id"] or not platforms.configured(settings, p["platform"]):
            continue
        try:
            if p["platform"] == "youtube":
                status = platforms.youtube_status(settings, p["metricool_post_id"])
                if status == "scheduled" and p["status"] in ("uploaded", "private_locked"):
                    status = "private_locked"   # uploaded but YouTube keeps it private
            elif p["platform"] == "tiktok":
                status = platforms.tiktok_status(settings, p["metricool_post_id"])
            else:
                continue
        except platforms.PlatformError as exc:
            ledger.log("warn", f"status check failed: {exc}", p["video_id"])
            continue
        if status != p["status"]:
            ledger.update_post(p["video_id"], p["platform"], status=status)
            if status == "error":
                ledger.log("error", f"{p['platform']} yayını platformda başarısız oldu", p["video_id"])
            _refresh_video_status(settings, ledger, p["video_id"])
        out.append({"video_id": p["video_id"], "platform": p["platform"], "status": status})
    return out
