"""Read-only health check of every integration. Sends nothing, posts nothing, spends nothing.

Each integration has its own function so CI can run them as separate steps,
each step receiving only its own secret:  python -m studio check --only google_tts
"""
from __future__ import annotations

import shutil

import requests

from . import google_auth
from .config import Settings

OK, MISSING, FAIL = "OK", "EKSİK", "HATA"


def _row(name: str, status: str, detail: str) -> dict:
    return {"integration": name, "status": status, "detail": detail}


def _mask(text: str, *secrets: str | None) -> str:
    for sec in secrets:
        if sec:
            text = text.replace(sec, "***")
    return text


def check_ffmpeg(s: Settings) -> dict:
    path = shutil.which("ffmpeg")
    return _row("ffmpeg", OK, path) if path else _row("ffmpeg", MISSING, "kurulu değil (bağlantı testinde gerekmez)")


def check_llm(s: Settings) -> dict:
    """GET /models: free on every OpenAI-compatible API."""
    if not s.llm_base_url:
        return _row("Senaryo modeli", MISSING, "GEMINI_API_KEY (veya STUDIO_LLM_BASE_URL) boş")
    name = "Senaryo modeli (Gemini)" if "generativelanguage.googleapis.com" in s.llm_base_url else "Senaryo modeli"
    try:
        h = {"Authorization": f"Bearer {s.llm_api_key}"} if s.llm_api_key else {}
        r = requests.get(s.llm_base_url.rstrip("/") + "/models", headers=h, timeout=20)
        if not r.ok:
            return _row(name, FAIL, f"GET /models HTTP {r.status_code}")
        ids = [m.get("id", "") for m in (r.json().get("data") or [])]
        want = s.llm_model
        has = any(i == want or i.endswith("/" + want) for i in ids) or want == "auto"
        lite = [i.split("/")[-1] for i in ids if "flash-lite" in i]
        fb = s.llm_fallback_model
        fb_note = ""
        if fb:
            fb_has = any(i == fb or i.endswith("/" + fb) for i in ids)
            fb_note = f"; yedek '{fb}' {'var' if fb_has else 'YOK'}"
        return _row(name, OK if has else FAIL,
                    f"GET /models HTTP 200, {len(ids)} model; '{want}' {'var' if has else 'YOK'}{fb_note}"
                    + (f"; flash-lite: {', '.join(lite)[:200]}" if lite else "")
                    + ("" if has else "; örnek: " + ", ".join(i.split("/")[-1] for i in ids if "flash" in i)[:300]))
    except requests.RequestException as exc:
        return _row("Senaryo modeli", FAIL, type(exc).__name__)


def check_google_tts(s: Settings) -> dict:
    """voices.list: lists voices, synthesises nothing; TTS bills only synthesised characters."""
    name = "Google TTS"
    if not google_auth.configured(s):
        return _row(name, MISSING, "GOOGLE_TTS_API_KEY veya GOOGLE_TTS_CREDENTIALS_JSON boş")
    try:
        auth = google_auth.resolve(s)
    except google_auth.GoogleAuthError as exc:
        return _row(name, FAIL, str(exc))
    try:
        r = requests.get("https://texttospeech.googleapis.com/v1/voices", params={"languageCode": "tr-TR", **auth.params},
                         headers=auth.headers, timeout=20)
    except requests.RequestException as exc:
        return _row(name, FAIL, type(exc).__name__)
    switch = f"gerçek ses üretimi {'AÇIK' if s.tts_enabled else 'KAPALI'}"
    if r.ok:
        voices = r.json().get("voices", [])
        names = sorted(v["name"] for v in voices)
        has = s.google_tts_voice in names
        wavenet = sum(1 for n in names if "Wavenet" in n)
        return _row(name, OK if has else FAIL,
                    f"GET /v1/voices HTTP {r.status_code} (ücretsiz), yöntem {auth.describe()}; "
                    f"{len(names)} Türkçe ses ({wavenet} WaveNet); {s.google_tts_voice} {'mevcut' if has else 'YOK'}; {switch}")
    return _row(name, FAIL, f"GET /v1/voices HTTP {r.status_code}: {explain_google_error(r, s)}")


def explain_google_error(r: requests.Response, s: Settings) -> str:
    """One-line, secret-free reason from a Google API error body."""
    status, reasons, message = "", [], ""
    try:
        err = r.json().get("error", {})
        status = err.get("status", "")
        message = err.get("message", "")
        reasons = [d.get("reason") for d in err.get("details", []) if d.get("reason")]
    except ValueError:
        message = r.text
    tags = set(reasons) | {status}
    hints = {
        "SERVICE_DISABLED": "Cloud Text-to-Speech API bu projede etkin değil",
        "BILLING_DISABLED": "projede faturalandırma etkin değil (ücretsiz kota için bile gerekli)",
        "API_KEY_INVALID": "API anahtarı geçersiz",
        "API_KEY_SERVICE_BLOCKED": "API anahtarı Text-to-Speech API'yi kullanacak şekilde kısıtlanmamış",
        "API_KEY_HTTP_REFERRER_BLOCKED": "API anahtarında web sitesi kısıtlaması var; 'Uygulama kısıtlaması: Yok' olmalı",
        "API_KEY_IP_ADDRESS_BLOCKED": "API anahtarında IP kısıtlaması var",
        "ACCESS_TOKEN_SCOPE_INSUFFICIENT": "servis hesabı yetkisi yetersiz",
    }
    hint = next((h for k, h in hints.items() if k in tags), "")
    msg = " ".join(google_auth.mask(message, s).split())[:180]
    parts = [p for p in (hint, "/".join(sorted(t for t in tags if t)), msg) if p]
    return " | ".join(parts) or "bilinmeyen hata"


def check_runway(s: Settings) -> dict:
    """GET /v1/organization: authentication + credit balance, free."""
    if not s.runway_api_key:
        return _row("Runway", MISSING, "RUNWAY_API_KEY boş")
    if not s.runway_api_key.startswith("key_"):
        return _row("Runway", FAIL, f"RUNWAY_API_KEY dolu ({len(s.runway_api_key)} karakter) ama 'key_' ile "
                    "başlamıyor; yanlış değer kopyalanmış olabilir")
    try:
        r = requests.get("https://api.dev.runwayml.com/v1/organization", timeout=20, headers={
            "Authorization": f"Bearer {s.runway_api_key}", "X-Runway-Version": "2024-11-06"})
    except requests.RequestException as exc:
        return _row("Runway", FAIL, type(exc).__name__)
    if r.ok:
        return _row("Runway", OK, f"GET /v1/organization HTTP {r.status_code} (ücretsiz); kredi bakiyesi "
                    f"{r.json().get('creditBalance')}; günlük sınır {s.runway_daily_credit_cap}; ücretli üretim "
                    f"{'AÇIK' if s.paid_generation else 'KAPALI'}")
    return _row("Runway", FAIL, f"GET /v1/organization HTTP {r.status_code}: {_mask(r.text[:200], s.runway_api_key)}")


def check_metricool(s: Settings) -> dict:
    """List brands: read-only."""
    name = "Metricool API"
    if not (s.metricool_token and s.metricool_user_id):
        return _row(name, MISSING, "METRICOOL_USER_TOKEN / METRICOOL_USER_ID boş")
    from .metricool import Metricool, MetricoolError
    try:
        brands = Metricool.from_settings(s).brands()
    except MetricoolError as exc:
        return _row(name, FAIL, _mask(str(exc)[:200], s.metricool_token))
    data = brands.get("data", brands) if isinstance(brands, dict) else brands
    n = len(data) if isinstance(data, list) else "?"
    if not s.metricool_blog_id:
        return _row(name, MISSING, f"{n} marka; METRICOOL_BLOG_ID boş")
    return _row(name, OK, f"GET /v2/settings/brands başarılı; {n} marka")


def check_youtube(s: Settings) -> dict:
    """Token refresh + channels.list(mine): reads the channel name, uploads nothing."""
    from . import platforms
    name = "YouTube (resmî API)"
    if not platforms.configured(s, "youtube"):
        return _row(name, MISSING, "YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET / YOUTUBE_REFRESH_TOKEN boş")
    try:
        tok = platforms.youtube_token(s)
        r = requests.get("https://www.googleapis.com/youtube/v3/channels", timeout=20,
                         params={"part": "snippet", "mine": "true"}, headers={"Authorization": f"Bearer {tok}"})
        if not r.ok:
            return _row(name, FAIL, f"channels.list HTTP {r.status_code}")
        items = r.json().get("items") or []
        if not items:
            return _row(name, FAIL, "bu hesapta YouTube kanalı yok")
        # Reading the channel works with a read-only token; uploading needs the
        # youtube.upload (or full youtube) scope, so check the token's scopes too.
        info = requests.post("https://oauth2.googleapis.com/tokeninfo", data={"access_token": tok}, timeout=20)
        if not info.ok:
            return _row(name, FAIL, f"kanal: {items[0]['snippet']['title']}; yetki bilgisi okunamadı "
                                    f"(tokeninfo HTTP {info.status_code})")
        scopes = set((info.json().get("scope") or "").split())
        can_upload = bool(scopes & {"https://www.googleapis.com/auth/youtube.upload",
                                    "https://www.googleapis.com/auth/youtube",
                                    "https://www.googleapis.com/auth/youtube.force-ssl"})
        title = items[0]["snippet"]["title"]
        if not can_upload:
            granted = ", ".join(sorted(x.rsplit("/", 1)[-1] for x in scopes)) or "yok"
            return _row(name, FAIL, f"kanal: {title}; ama YOUTUBE_REFRESH_TOKEN video yükleme iznine "
                                    f"(youtube.upload) sahip değil (token'daki izinler: {granted}); "
                                    "bir kez yeniden yetkilendirme gerekli")
        return _row(name, OK, f"kanal: {title}; video yükleme izni var")
    except platforms.PlatformError as exc:
        return _row(name, FAIL, str(exc)[:200])
    except requests.RequestException as exc:
        return _row(name, FAIL, type(exc).__name__)


def check_instagram(s: Settings) -> dict:
    """GET /me and the 24-hour publishing limit: reads only."""
    from . import platforms
    name = "Instagram (resmî API)"
    if not platforms.configured(s, "instagram"):
        return _row(name, MISSING, "INSTAGRAM_ACCESS_TOKEN boş")
    try:
        base = f"{platforms.IG_HOST}/{s.instagram_api_version}"
        r = requests.get(f"{base}/me", timeout=20, params={"fields": "user_id,username,account_type",
                                                          "access_token": s.instagram_token})
        if not r.ok:
            return _row(name, FAIL, _mask(f"/me HTTP {r.status_code} {r.text[:150]}", s.instagram_token))
        me = r.json()
        lim = requests.get(f"{base}/{me.get('user_id')}/content_publishing_limit", timeout=20,
                           params={"fields": "quota_usage,config", "access_token": s.instagram_token})
        used = ""
        if lim.ok and lim.json().get("data"):
            d = lim.json()["data"][0]
            used = f", son 24 saatte {d.get('quota_usage', 0)}/{(d.get('config') or {}).get('quota_total', 100)} gönderi"
        return _row(name, OK, f"@{me.get('username')} ({me.get('account_type', '?')}){used}")
    except requests.RequestException as exc:
        return _row(name, FAIL, type(exc).__name__)


def check_tiktok(s: Settings) -> dict:
    """Token refresh + creator_info: shows which privacy levels TikTok allows, posts nothing."""
    from . import platforms
    name = "TikTok (resmî API)"
    if not platforms.configured(s, "tiktok"):
        return _row(name, MISSING, "TIKTOK_CLIENT_KEY / TIKTOK_CLIENT_SECRET / TIKTOK_REFRESH_TOKEN boş")
    try:
        tokens = platforms.tiktok_tokens(s)
        r = requests.post(f"{platforms.TT_HOST}/v2/post/publish/creator_info/query/", timeout=20,
                          headers={"Authorization": f"Bearer {tokens['access_token']}",
                                   "Content-Type": "application/json; charset=UTF-8"})
        if not r.ok:
            return _row(name, FAIL, f"creator_info HTTP {r.status_code}")
        d = r.json().get("data", {})
        opts = d.get("privacy_level_options") or []
        note = "herkese açık yayın mümkün" if "PUBLIC_TO_EVERYONE" in opts else \
            "yalnızca gizli (SELF_ONLY) yayın: TikTok uygulama denetimi bekleniyor"
        return _row(name, OK, f"@{d.get('creator_username', '?')}; {note}")
    except platforms.PlatformError as exc:
        return _row(name, FAIL, str(exc)[:200])
    except requests.RequestException as exc:
        return _row(name, FAIL, type(exc).__name__)


def check_github_secrets(s: Settings) -> dict:
    """Reads the repository's public key (needs Secrets: read). Writes nothing."""
    name = "GitHub anahtar yenileme"
    if not s.secrets_token:
        return _row(name, MISSING, "STUDIO_SECRETS_TOKEN boş")
    try:
        r = requests.get(f"https://api.github.com/repos/{s.github_repo}/actions/secrets/public-key", timeout=20,
                         headers={"Authorization": f"Bearer {s.secrets_token}",
                                  "Accept": "application/vnd.github+json"})
        if r.status_code == 200:
            return _row(name, OK, f"{s.github_repo} secret erişimi var (yalnızca okundu)")
        return _row(name, FAIL, f"HTTP {r.status_code}: izinlerde 'Secrets: Read and write' ve "
                                f"depo olarak freellmapi seçili olmalı")
    except requests.RequestException as exc:
        return _row(name, FAIL, type(exc).__name__)


def check_safety(s: Settings) -> dict:
    return _row("Güvenlik", OK, f"motor={s.engine or 'ikisi'}, platformlar={','.join(s.platforms)}, "
                f"yayın={s.publisher}, dry_run={s.dry_run}, auto_publish={s.auto_publish}, "
                f"paid_generation={s.paid_generation}, tts_enabled={s.tts_enabled}")


CHECKS = {
    "ffmpeg": check_ffmpeg,
    "llm": check_llm,
    "google_tts": check_google_tts,
    "runway": check_runway,
    "metricool": check_metricool,
    "youtube": check_youtube,
    "instagram": check_instagram,
    "tiktok": check_tiktok,
    "github_secrets": check_github_secrets,
    "safety": check_safety,
}


def run(s: Settings, only: list[str] | None = None) -> list[dict]:
    names = only or list(CHECKS)
    unknown = [n for n in names if n not in CHECKS]
    if unknown:
        raise ValueError(f"unknown check(s): {', '.join(unknown)}; choose from {', '.join(CHECKS)}")
    return [CHECKS[n](s) for n in names]
