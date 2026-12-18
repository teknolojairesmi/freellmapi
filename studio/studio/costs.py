"""Cost estimates (before production) and actual cost bookkeeping."""
from __future__ import annotations

from datetime import datetime, timezone

from .config import Settings
from .db import Ledger

RUNWAY_USD_PER_CREDIT = 0.01


def month_prefix() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def tts_usd(settings: Settings, ledger: Ledger, chars: int) -> float:
    """USD for `chars` given what was already used this month (free tier first)."""
    used = ledger.month_units("google_tts", month_prefix())
    free_left = max(settings.google_tts_free_chars_month - used, 0)
    billable = max(chars - free_left, 0)
    return billable * settings.google_tts_usd_per_char


def estimate(settings: Settings, ledger: Ledger, script: dict) -> dict:
    engine = script.get("engine", "tech")
    if engine == "tech":
        # Google bills the SSML that is actually sent (marks included), so count exactly that.
        from .tts import _ssml_for_chunks
        chars = sum(len(_ssml_for_chunks(s.get("narration", ""))[0]) for s in script["scenes"])
        if settings.tts_provider != "google":
            return {"service": settings.tts_provider, "units": chars, "unit": "chars", "usd": 0.0}
        return {"service": "google_tts", "units": chars, "unit": "chars", "usd": round(tts_usd(settings, ledger, chars), 4)}
    seconds = sum(int(s.get("duration", 5)) for s in script["scenes"])
    credits = seconds * settings.runway_credits_per_second
    return {"service": "runway", "units": credits, "unit": "credits", "usd": round(credits * RUNWAY_USD_PER_CREDIT, 2),
            "seconds": seconds}


def summary(ledger: Ledger) -> dict:
    m = month_prefix()
    return {
        "month": m,
        "google_tts_chars": ledger.month_units("google_tts", m),
        "runway_credits": ledger.month_units("runway", m),
        "usd": round(sum(r["usd"] for r in ledger.conn.execute(
            "SELECT usd FROM costs WHERE estimated=0 AND created_at LIKE ?", (f"{m}%",))), 2),
    }
