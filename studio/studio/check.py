"""Read-only health check of every integration. Sends nothing, posts nothing, spends nothing."""
from __future__ import annotations

import shutil

import requests

from .config import Settings

OK, MISSING, FAIL = "OK", "EKSİK", "HATA"


def _row(name: str, status: str, detail: str) -> dict:
    return {"integration": name, "status": status, "detail": detail}


def run(s: Settings) -> list[dict]:
    rows = []
    if shutil.which("ffmpeg"):
        rows.append(_row("ffmpeg", OK, shutil.which("ffmpeg")))
    else:
        rows.append(_row("ffmpeg", MISSING, "kurulu değil (bağlantı testinde gerekmez)"))

    # Script model: GET /models (free).
    if not s.llm_base_url:
        rows.append(_row("Senaryo modeli", MISSING, "STUDIO_LLM_BASE_URL boş"))
    else:
        try:
            h = {"Authorization": f"Bearer {s.llm_api_key}"} if s.llm_api_key else {}
            r = requests.get(s.llm_base_url.rstrip("/") + "/models", headers=h, timeout=20)
            rows.append(_row("Senaryo modeli", OK if r.ok else FAIL, f"HTTP {r.status_code}"))
        except requests.RequestException as exc:
            rows.append(_row("Senaryo modeli", FAIL, str(exc)[:200]))

    # Google TTS: list Turkish voices (free call, no characters billed).
    if not s.google_tts_api_key:
        rows.append(_row("Google TTS", MISSING, "GOOGLE_TTS_API_KEY boş"))
    else:
        try:
            r = requests.get("https://texttospeech.googleapis.com/v1/voices", params={
                "languageCode": "tr-TR", "key": s.google_tts_api_key}, timeout=20)
            if r.ok:
                names = [v["name"] for v in r.json().get("voices", [])]
                found = s.google_tts_voice in names
                rows.append(_row("Google TTS", OK if found else FAIL,
                                 f"{len(names)} Türkçe ses; {s.google_tts_voice} {'var' if found else 'YOK'}"))
            else:
                rows.append(_row("Google TTS", FAIL, f"HTTP {r.status_code}: {r.text[:200]}"))
        except requests.RequestException as exc:
            rows.append(_row("Google TTS", FAIL, str(exc)[:200]))

    # Runway: organization endpoint returns the credit balance (free).
    if not s.runway_api_key:
        rows.append(_row("Runway", MISSING, "RUNWAY_API_KEY boş"))
    elif not s.runway_api_key.startswith("key_"):
        # Describe the shape only; never print the value.
        rows.append(_row("Runway", FAIL, f"RUNWAY_API_KEY dolu ({len(s.runway_api_key)} karakter) ama 'key_' ile "
                         "başlamıyor; Runway API anahtarı 'key_' ile başlar. Yanlış değer kopyalanmış olabilir"))
    else:
        try:
            r = requests.get("https://api.dev.runwayml.com/v1/organization", timeout=20, headers={
                "Authorization": f"Bearer {s.runway_api_key}", "X-Runway-Version": "2024-11-06"})
            if r.ok:
                credits = r.json().get("creditBalance")
                rows.append(_row("Runway", OK, f"GET /v1/organization HTTP {r.status_code} (ücretsiz); "
                                 f"kredi bakiyesi {credits}; günlük sınır {s.runway_daily_credit_cap}; "
                                 f"ücretli üretim {'AÇIK' if s.paid_generation else 'KAPALI'}"))
            else:
                # Server error text never contains our key, but trim and mask defensively.
                msg = r.text[:200].replace(s.runway_api_key, "***")
                rows.append(_row("Runway", FAIL, f"GET /v1/organization HTTP {r.status_code}: {msg}"))
        except requests.RequestException as exc:
            rows.append(_row("Runway", FAIL, type(exc).__name__))

    # Metricool: list brands (read-only).
    if not (s.metricool_token and s.metricool_user_id):
        rows.append(_row("Metricool API", MISSING, "METRICOOL_USER_TOKEN / METRICOOL_USER_ID boş"))
    else:
        from .metricool import Metricool, MetricoolError
        try:
            brands = Metricool.from_settings(s).brands()
            data = brands.get("data", brands) if isinstance(brands, dict) else brands
            n = len(data) if isinstance(data, list) else "?"
            detail = f"{n} marka"
            if not s.metricool_blog_id:
                detail += "; METRICOOL_BLOG_ID boş"
            rows.append(_row("Metricool API", OK if s.metricool_blog_id else MISSING, detail))
        except MetricoolError as exc:
            rows.append(_row("Metricool API", FAIL, str(exc)[:200]))

    rows.append(_row("Video barındırma (GitHub)", OK if s.github_token else MISSING,
                     "GITHUB_TOKEN var" if s.github_token else "GitHub Actions içinde otomatik gelir"))
    rows.append(_row("Güvenlik", OK, f"dry_run={s.dry_run}, auto_publish={s.auto_publish}, "
                     f"paid_generation={s.paid_generation}"))
    return rows
