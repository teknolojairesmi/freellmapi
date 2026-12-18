"""Store a renewed OAuth token back into this repository's GitHub Actions secrets.

Instagram long-lived tokens must be renewed before 60 days, and TikTok may hand
out a new refresh token. GitHub's official API takes the value encrypted with
the repository's public key (libsodium sealed box), so the token never appears
in logs, files or the data branch. Needs STUDIO_SECRETS_TOKEN: a fine-grained
token for this repository only with "Secrets: read and write".
"""
from __future__ import annotations

import base64

import requests

from .config import Settings

API = "https://api.github.com"


class SecretStoreError(RuntimeError):
    pass


def available(settings: Settings) -> bool:
    return bool(settings.secrets_token and settings.github_repo)


def store(settings: Settings, name: str, value: str) -> None:
    if not available(settings):
        raise SecretStoreError("STUDIO_SECRETS_TOKEN is not set")
    from nacl import encoding, public  # pynacl

    h = {"Authorization": f"Bearer {settings.secrets_token}", "Accept": "application/vnd.github+json"}
    r = requests.get(f"{API}/repos/{settings.github_repo}/actions/secrets/public-key", headers=h, timeout=30)
    if r.status_code != 200:
        raise SecretStoreError(f"cannot read repository public key: HTTP {r.status_code}")
    key = r.json()
    box = public.SealedBox(public.PublicKey(key["key"].encode(), encoding.Base64Encoder()))
    sealed = base64.b64encode(box.encrypt(value.encode())).decode()
    r = requests.put(f"{API}/repos/{settings.github_repo}/actions/secrets/{name}", headers=h, timeout=30,
                     json={"encrypted_value": sealed, "key_id": key["key_id"]})
    if r.status_code not in (201, 204):
        raise SecretStoreError(f"cannot store secret {name}: HTTP {r.status_code}")
