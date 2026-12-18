"""Daily run: 2 tech + 2 comedy, produce, QC, then publish what is allowed."""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from . import google_auth, pipeline, publisher, report, trends
from .config import Settings
from .db import Ledger
from .script import ScriptError, generate

QUOTA = {"tech": 2, "comedy": 2}


def run_daily(settings: Settings, ledger: Ledger) -> dict:
    day = datetime.now(ZoneInfo(settings.timezone)).strftime("%Y%m%d")
    summary: dict = {"day": day, "produced": [], "skipped": [], "published": []}
    for engine, quota in QUOTA.items():
        if engine == "comedy" and not settings.paid_generation:
            summary["skipped"].append("comedy: paid generation disabled (STUDIO_PAID_GENERATION)")
            ledger.log("info", "comedy skipped: paid generation disabled")
            continue
        if engine == "comedy" and not settings.runway_api_key:
            summary["skipped"].append("comedy: RUNWAY_API_KEY not configured")
            ledger.log("warn", "comedy skipped: Runway not configured")
            continue
        if engine == "tech" and settings.tts_provider == "google" and not settings.tts_enabled:
            summary["skipped"].append("tech: Google voice disabled (STUDIO_TTS_ENABLED)")
            ledger.log("info", "tech skipped: Google voice disabled")
            continue
        if engine == "tech" and settings.tts_provider == "google" and not google_auth.configured(settings):
            summary["skipped"].append("tech: Google TTS credentials not configured")
            ledger.log("warn", "tech skipped: Google TTS not configured")
            continue
        have = sum(1 for v in ledger.videos_created_on(day) if v["engine"] == engine)
        for _ in range(max(quota - have, 0)):
            try:
                script = generate(settings, engine, ledger.recent_topics(engine), trends.notes(settings, ledger, engine))
                vid = pipeline.register(settings, ledger, script)
            except (ScriptError, ValueError) as exc:
                ledger.log("error", f"{engine} script failed: {exc}")
                summary["skipped"].append(f"{engine}: {exc}")
                continue
            res = pipeline.produce(settings, ledger, vid)
            summary["produced"].append({"id": vid, "qc": res.get("ok"), "problems": res.get("problems")})
    # Publish only approved videos, or everything QC-passed once auto mode is on.
    try:
        summary["published"] = publisher.publish_ready(settings, ledger)
    except Exception as exc:  # noqa: BLE001
        ledger.log("error", f"publish step failed: {exc}")
        summary["published"] = [f"ERROR: {exc}"]
    try:
        publisher.sync_status(settings, ledger)
    except Exception as exc:  # noqa: BLE001
        ledger.log("warn", f"status sync skipped: {exc}")
    summary["report"] = report.daily(settings, ledger, day)
    return summary
