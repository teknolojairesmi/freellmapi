"""Script generation and validation for both engines.

A script is one JSON document that carries everything the delivery list asks for:
idea, three titles, thumbnail idea, scene-by-scene script, visual prompts,
voice-over text, sound design, and a separate caption for each platform.
"""
from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path
from typing import Any

import requests

from .config import STUDIO_ROOT, Settings

PROMPTS = STUDIO_ROOT / "prompts"
PLATFORMS = ("youtube", "instagram", "tiktok")
# Facebook Reels is optional: its caption is checked when present and the
# publisher only posts there when STUDIO_PLATFORMS lists it.
OPTIONAL_PLATFORMS = ("facebook",)

# Format lock: each engine has its own format, and fields that belong to the
# other engine are rejected so the two can never be mixed.
FORBIDDEN_SCENE_FIELDS = {
    "comedy": ("narration", "onscreen", "subtitles", "accent"),
    "tech": ("action", "dialogue", "camera", "expression"),
}
FORBIDDEN_SCRIPT_FIELDS = {"comedy": ("subtitles", "narration"), "tech": ("characters",)}


class ScriptError(ValueError):
    pass


class ScriptUnavailable(ScriptError):
    """The model service is down or busy: stop asking for more scripts today."""


class ScriptTimeout(ScriptUnavailable):
    """The request reached the model but no answer came in time: it may still count."""


def slugify(text: str, max_len: int = 40) -> str:
    table = str.maketrans("çğıöşüÇĞİÖŞÜ", "cgiosuCGIOSU")
    text = unicodedata.normalize("NFKD", text.translate(table)).encode("ascii", "ignore").decode()
    text = re.sub(r"[^a-zA-Z0-9]+", "-", text).strip("-").lower()
    return text[:max_len].rstrip("-") or "video"


def topic_key(topic: str) -> str:
    """Order-insensitive key so the same idea phrased differently is caught."""
    words = sorted({w for w in slugify(topic, 200).split("-") if len(w) > 2})
    return "-".join(words)


def _hashtag(tag: str) -> str:
    tag = tag.strip().lstrip("#")
    tag = re.sub(r"\s+", "", tag)
    return f"#{tag}" if tag else ""


def validate(script: dict[str, Any], engine: str) -> list[str]:
    """Return a list of problems. Empty list means the script is publishable."""
    problems: list[str] = []
    for key in ("topic", "idea", "titles", "thumbnail_idea", "hook", "scenes", "cta", "sound_design", "captions"):
        if not script.get(key):
            problems.append(f"missing field: {key}")
    if problems:
        return problems

    if script.get("engine") and script["engine"] != engine:
        problems.append(f"script is for engine '{script['engine']}', not '{engine}'")
    for key in FORBIDDEN_SCRIPT_FIELDS.get(engine, ()):
        if key in script:
            problems.append(f"format lock: '{key}' is not allowed in the {engine} engine")
    for i, sc in enumerate(script["scenes"], 1):
        bad = [k for k in FORBIDDEN_SCENE_FIELDS.get(engine, ()) if k in sc]
        if bad:
            problems.append(f"format lock: scene {i} has {', '.join(bad)} (not allowed in the {engine} engine)")

    if len(script["titles"]) != 3:
        problems.append("titles must have exactly 3 alternatives")
    scenes = script["scenes"]
    if not 3 <= len(scenes) <= 9:
        problems.append("scene count must be 3-9")
    for i, sc in enumerate(scenes, 1):
        if not sc.get("visual_prompt"):
            problems.append(f"scene {i}: missing visual_prompt")
        if engine == "tech" and not sc.get("narration"):
            problems.append(f"scene {i}: missing narration")
        if engine == "comedy" and not (sc.get("action") and "dialogue" in sc):
            problems.append(f"scene {i}: missing action/dialogue")

    if engine == "tech":
        words = sum(len(sc.get("narration", "").split()) for sc in scenes)
        # Turkish narration at ~2.3 words/s keeps the video in the 30-60 s window.
        if not 65 <= words <= 140:
            problems.append(f"narration has {words} words; target 65-140 for 30-60 s")

    caps = script["captions"]
    for p in PLATFORMS:
        if p not in caps:
            problems.append(f"captions.{p} missing")
    if problems:
        return problems

    yt, ig, tt = caps["youtube"], caps["instagram"], caps["tiktok"]
    if not yt.get("title") or len(yt["title"]) > 100:
        problems.append("youtube.title must be 1-100 chars")
    if len(yt.get("description", "")) > 4900:
        problems.append("youtube.description too long")
    if len(",".join(yt.get("tags", []))) > 480:
        problems.append("youtube.tags exceed 500 chars")
    ig_tags = [t for t in ig.get("hashtags", []) if t.strip()]
    if len(ig_tags) != 5:
        problems.append(f"instagram needs exactly 5 hashtags, got {len(ig_tags)}")
    if len(render_caption("instagram", ig)) > 2200:
        problems.append("instagram caption > 2200 chars")
    if len(render_caption("tiktok", tt)) > 2200:
        problems.append("tiktok caption > 2200 chars")
    if not tt.get("hashtags"):
        problems.append("tiktok needs hashtags")

    texts = [yt.get("description", "").strip(), ig.get("caption", "").strip(), tt.get("caption", "").strip()]
    if "facebook" in caps:
        fb = caps["facebook"]
        if not fb.get("caption", "").strip():
            problems.append("facebook.caption empty")
        elif len(render_caption("facebook", fb)) > 2200:
            problems.append("facebook caption > 2200 chars")
        texts.append(fb.get("caption", "").strip())
    if len({t.lower() for t in texts}) < len(texts):
        problems.append("platform captions must all be different")
    return problems


def render_caption(platform: str, data: dict[str, Any]) -> str:
    """The exact text that goes into the Metricool post for that platform."""
    if platform == "youtube":
        tags = " ".join(_hashtag(t) for t in data.get("hashtags", ["#shorts"]))
        return f"{data.get('description', '').strip()}\n\n{tags}".strip()
    tags = " ".join(_hashtag(t) for t in data.get("hashtags", []))
    return f"{data.get('caption', '').strip()}\n\n{tags}".strip()


def load_script(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


# ---------------------------------------------------------------------------
# LLM generation (OpenAI-compatible endpoint; freellmapi gateway by default)
# ---------------------------------------------------------------------------

def _chat(settings: Settings, system: str, user: str) -> str:
    if not settings.llm_base_url:
        raise ScriptError("STUDIO_LLM_BASE_URL is not set; cannot generate scripts automatically")
    headers = {"Content-Type": "application/json"}
    if settings.llm_api_key:
        headers["Authorization"] = f"Bearer {settings.llm_api_key}"
    body = {
        "model": settings.llm_model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": 0.9,
        "response_format": {"type": "json_object"},
    }
    # Free APIs are sometimes busy (429/5xx): wait and try again a few times.
    # A failed or refused request is not billed and does not count as a script call.
    import time
    last = ""
    for wait in (0, 15, 45, 90):
        time.sleep(wait)
        try:
            r = requests.post(settings.llm_base_url.rstrip("/") + "/chat/completions", json=body, headers=headers,
                              timeout=180)
        except (requests.exceptions.InvalidURL, requests.exceptions.MissingSchema,
                requests.exceptions.InvalidSchema) as exc:
            raise ScriptError(f"script model address is invalid ({type(exc).__name__}); not retried") from exc
        except requests.exceptions.ReadTimeout as exc:
            # The server may still be writing the answer: never send the same request twice.
            raise ScriptTimeout("script model did not answer within 180 s; not retried") from exc
        except requests.RequestException as exc:  # connection never made: safe to retry
            last = type(exc).__name__
            continue
        if r.status_code in (429, 500, 502, 503, 504):
            last = f"HTTP {r.status_code}"
            continue
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]
    raise ScriptUnavailable(f"script model unavailable after 4 tries ({last})")


def _extract_json(text: str) -> dict[str, Any]:
    text = text.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(json)?", "", text).rstrip("`").strip()
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end < 0:
        raise ScriptError("model did not return JSON")
    return json.loads(text[start:end + 1])


def _check_calls(settings: Settings, ledger: Any) -> None:
    """Free-quota guard: at most STUDIO_LLM_MAX_CALLS_PER_DAY answered script calls per engine."""
    if ledger is None:
        return
    from datetime import datetime, timezone
    day = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    used = ledger.day_units("llm", day)
    if used >= settings.llm_max_calls_per_day:
        raise ScriptError(f"daily script-call limit reached ({int(used)}/{settings.llm_max_calls_per_day})")


def _record_call(ledger: Any) -> None:
    """Count a call only once the model actually answered (failed requests use no quota)."""
    if ledger is not None:
        ledger.add_cost("llm", 1, "request", 0.0)


def generate(settings: Settings, engine: str, avoid_topics: list[str], trend_notes: str = "",
             attempts: int = 3, ledger: Any = None) -> dict[str, Any]:
    system = (PROMPTS / f"{engine}_system.md").read_text(encoding="utf-8")
    user = (
        "Daha önce işlenen konular (bunları ve benzerlerini TEKRAR ETME):\n- "
        + "\n- ".join(avoid_topics or ["(henüz yok)"])
        + ("\n\nGüncel trend notları:\n" + trend_notes if trend_notes else "")
        + "\n\nYeni ve özgün bir video senaryosu üret. Sadece JSON döndür."
    )
    last: list[str] = []
    for _ in range(attempts):
        _check_calls(settings, ledger)
        try:
            answer = _chat(settings, system, user)
        except ScriptTimeout:
            _record_call(ledger)  # the model may have worked on it: count it, stay under the limit
            raise
        _record_call(ledger)
        script = _extract_json(answer)
        script["engine"] = engine
        last = validate(script, engine)
        if not last:
            return script
        user += "\n\nÖnceki denemenin sorunları, düzelt: " + "; ".join(last)
    raise ScriptError("script failed validation: " + "; ".join(last))
