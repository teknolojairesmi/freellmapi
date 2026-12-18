"""Google Cloud authentication for Text-to-Speech, without ever writing secrets to disk or logs.

Two supported methods (first one found wins):
1. GOOGLE_TTS_API_KEY            - API key restricted to the Text-to-Speech API.
2. GOOGLE_TTS_CREDENTIALS_JSON   - full service-account JSON pasted into a GitHub secret.
                                   Exchanged in memory for a short-lived OAuth token
                                   (requires the optional `google-auth` package).
"""
from __future__ import annotations

import json
from dataclasses import dataclass

from .config import Settings

SCOPE = "https://www.googleapis.com/auth/cloud-platform"


class GoogleAuthError(RuntimeError):
    pass


@dataclass
class GoogleAuth:
    method: str            # "api_key" | "service_account"
    params: dict           # query parameters to add (API key)
    headers: dict          # headers to add (Bearer token)
    project: str | None = None

    def describe(self) -> str:
        """Safe, secret-free description for logs."""
        return self.method + (f" (proje {self.project})" if self.project else "")


def configured(s: Settings) -> bool:
    return bool(s.google_tts_api_key or s.google_tts_credentials_json)


def resolve(s: Settings) -> GoogleAuth:
    if s.google_tts_api_key:
        return GoogleAuth("api_key", {"key": s.google_tts_api_key}, {})
    if s.google_tts_credentials_json:
        try:
            info = json.loads(s.google_tts_credentials_json)
        except json.JSONDecodeError:
            raise GoogleAuthError("GOOGLE_TTS_CREDENTIALS_JSON geçerli bir JSON değil") from None
        if info.get("type") != "service_account":
            raise GoogleAuthError("GOOGLE_TTS_CREDENTIALS_JSON bir servis hesabı anahtarı değil")
        try:
            from google.auth.transport.requests import Request
            from google.oauth2 import service_account
        except ImportError:
            raise GoogleAuthError("servis hesabı için 'google-auth' paketi gerekli") from None
        try:
            creds = service_account.Credentials.from_service_account_info(info, scopes=[SCOPE])
            creds.refresh(Request())  # free token exchange, no TTS usage
        except Exception as exc:  # noqa: BLE001 - never echo the credential contents
            raise GoogleAuthError(f"servis hesabı token alınamadı ({type(exc).__name__})") from None
        return GoogleAuth("service_account", {}, {"Authorization": f"Bearer {creds.token}"},
                          info.get("project_id"))
    raise GoogleAuthError("GOOGLE_TTS_API_KEY veya GOOGLE_TTS_CREDENTIALS_JSON tanımlı değil")


def mask(text: str, s: Settings) -> str:
    """Remove any secret value that might appear in a server message."""
    for secret in (s.google_tts_api_key, s.google_tts_credentials_json):
        if secret:
            text = text.replace(secret, "***")
    return text
