"""Daily run, one engine at a time.

Since 2026-12-18 (user decision) only Motor B (technology) runs: 4 videos a
day during the first month, published at 12:00, 16:00, 20:00 and 21:00
Europe/Istanbul. Motor A (3D comedy) is
switched off; its code is kept but it never produces. A failure in one video
is caught, logged and never stops the next one.
"""
from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

from . import google_auth, pipeline, publisher, report, trends
from .config import ENGINE_LABEL, Settings
from .db import Ledger
from .render_tech import style_for
from .script import ScriptUnavailable, angle_for, generate

QUOTA = {"comedy": 0, "tech": 5}


def blocked_reason(settings: Settings, engine: str) -> str | None:
    """Why this engine cannot produce today (None = it can)."""
    if engine == "comedy":
        return "Motor A (3D komedi) kullanıcı kararıyla kapalı"
        # No free 3D renderer is wired in yet; the Runway path stays behind the
        # paid-generation switch, which only the user may turn on.
        if not settings.paid_generation:
            return "ücretsiz 3D render motoru henüz bağlı değil; ücretli üretim (Runway) kapalı"
        if not settings.runway_api_key:
            return "RUNWAY_API_KEY yok"
    if engine == "tech" and settings.tts_provider == "google":
        if not settings.tts_enabled:
            return "Google seslendirme kapalı (STUDIO_TTS_ENABLED)"
        if not google_auth.configured(settings):
            return "Google TTS anahtarı yok"
    if not settings.llm_base_url:
        return "senaryo modeli bağlı değil (GEMINI_API_KEY veya STUDIO_LLM_BASE_URL)"
    return None


def run_engine(settings: Settings, ledger: Ledger, engine: str, extra: int | None = None) -> dict:
    day = datetime.now(ZoneInfo(settings.timezone)).strftime("%Y%m%d")
    out: dict = {"engine": engine, "label": ENGINE_LABEL[engine], "produced": [], "skipped": []}
    reason = blocked_reason(settings, engine)
    if reason:
        out["skipped"].append(reason)
        ledger.log("info", f"{engine} skipped: {reason}")
        return out
    have = sum(1 for v in ledger.videos_created_on(day) if v["engine"] == engine)
    count = extra if extra is not None else max(QUOTA[engine] - have, 0)
    for i in range(count):
        try:
            script = generate(settings, engine, ledger.recent_topics(engine),
                              trends.notes(settings, ledger, engine), ledger=ledger,
                              recent=ledger.recent_youtube_captions(engine),
                              angle=angle_for(day, have + i) if engine == "tech" else None)
            if engine == "tech":
                script["style"] = style_for(day, have + i)   # a different look for each video of the day
            vid = pipeline.register(settings, ledger, script)
        except ScriptUnavailable as exc:
            # The model service is down: do not hammer it for the remaining slots.
            ledger.log("error", f"{engine} script model unavailable, stopping today's production: {exc}")
            out["skipped"].append(str(exc)[:300])
            break
        except Exception as exc:  # noqa: BLE001 - one failed script must not stop the day
            ledger.log("error", f"{engine} script failed: {exc}")
            out["skipped"].append(str(exc)[:300])
            continue
        try:
            res = pipeline.produce(settings, ledger, vid)
        except Exception as exc:  # noqa: BLE001 - one broken video must not stop the next
            ledger.log("error", f"{engine} production failed: {exc}", vid)
            ledger.update_video(vid, status="failed")
            out["skipped"].append(f"{vid}: {exc}")
            continue
        out["produced"].append({"id": vid, "qc": res.get("ok"), "problems": res.get("problems")})
    return out


def run_daily(settings: Settings, ledger: Ledger, extra: int | None = None) -> dict:
    """Produce today's quota; with extra=N, produce N more videos on top (manual batch)."""
    day = datetime.now(ZoneInfo(settings.timezone)).strftime("%Y%m%d")
    engines = [settings.engine] if settings.engine else [e for e, q in QUOTA.items() if q]
    summary: dict = {"day": day, "engines": [], "published": []}
    for engine in engines:
        try:
            summary["engines"].append(run_engine(settings, ledger, engine, extra))
        except Exception as exc:  # noqa: BLE001 - isolate engines from each other
            ledger.log("error", f"{engine} run failed: {exc}")
            summary["engines"].append({"engine": engine, "error": str(exc)})
    # Publish only approved videos, or everything QC-passed once auto mode is on.
    try:
        summary["published"] = publisher.publish_ready(settings, ledger)
    except Exception as exc:  # noqa: BLE001
        ledger.log("error", f"publish step failed: {exc}")
        summary["published"] = [f"ERROR: {exc}"]
    if settings.metricool_token:
        try:
            publisher.sync_status(settings, ledger)
        except Exception as exc:  # noqa: BLE001
            ledger.log("warn", f"status sync skipped: {exc}")
    summary["report"] = report.daily(settings, ledger, day)
    return summary
