"""One shared monthly Google TTS character counter for every workflow.

Google's free tier (WaveNet: 4 million characters a month) counts for the whole
Google account, but each workflow keeps its own ledger (the test render even
starts from an empty one). This module keeps a single file, `tts-usage.json`,
on its own branch `studio-usage`, so every workflow sees the same monthly total:

    {"2026-12": {"chars": 12345, "runs": [{"at": "...", "chars": 857, "source": "..."}]}}

Every run reads it before synthesising anything and adds its billed characters
afterwards. Production stops (free-only mode) at STUDIO_TTS_MONTHLY_CAP
(default 3.5 million), well below the free tier. If the counter cannot be
read, synthesis is refused rather than risking a bill.
"""
from __future__ import annotations

import base64
import json
import os
import time
from datetime import datetime, timezone

import requests

from .config import Settings

API = "https://api.github.com"
BRANCH = "studio-usage"
FILE = "tts-usage.json"


class UsageError(RuntimeError):
    pass


def month() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


def available(settings: Settings) -> bool:
    return bool(settings.github_token and settings.github_repo)


def _h(settings: Settings) -> dict:
    return {"Authorization": f"Bearer {settings.github_token}", "Accept": "application/vnd.github+json"}


def _ensure_branch(settings: Settings) -> None:
    """Create the counter branch as an orphan (it holds only the counter file)."""
    repo, h = settings.github_repo, _h(settings)
    if requests.get(f"{API}/repos/{repo}/git/ref/heads/{BRANCH}", headers=h, timeout=30).status_code == 200:
        return
    content = json.dumps({}, indent=1) + "\n"
    blob = requests.post(f"{API}/repos/{repo}/git/blobs", headers=h, timeout=30,
                         json={"content": content, "encoding": "utf-8"}).json()["sha"]
    tree = requests.post(f"{API}/repos/{repo}/git/trees", headers=h, timeout=30,
                         json={"tree": [{"path": FILE, "mode": "100644", "type": "blob", "sha": blob}]}).json()["sha"]
    commit = requests.post(f"{API}/repos/{repo}/git/commits", headers=h, timeout=30,
                           json={"message": "Google TTS monthly usage counter", "tree": tree, "parents": []}).json()
    r = requests.post(f"{API}/repos/{repo}/git/refs", headers=h, timeout=30,
                      json={"ref": f"refs/heads/{BRANCH}", "sha": commit["sha"]})
    if r.status_code not in (201, 422):  # 422 = another run created it first
        raise UsageError(f"cannot create {BRANCH} branch: HTTP {r.status_code}")


def _read(settings: Settings) -> tuple[dict, str | None]:
    r = requests.get(f"{API}/repos/{settings.github_repo}/contents/{FILE}", params={"ref": BRANCH},
                     headers=_h(settings), timeout=30)
    if r.status_code == 404:
        return {}, None
    if r.status_code != 200:
        raise UsageError(f"cannot read usage counter: HTTP {r.status_code}")
    body = r.json()
    return json.loads(base64.b64decode(body["content"]).decode() or "{}"), body["sha"]


def used_this_month(settings: Settings) -> int:
    last = None
    for attempt in range(3):
        try:
            data, _ = _read(settings)
            return int(data.get(month(), {}).get("chars", 0))
        except (requests.RequestException, UsageError, ValueError) as exc:
            last = exc
            time.sleep(2 * (attempt + 1))
    raise UsageError(f"usage counter unreadable: {last}")


def add(settings: Settings, chars: int, source: str) -> int:
    """Add billed characters; retries on concurrent updates. Returns the new monthly total."""
    if chars <= 0:
        return used_this_month(settings)
    _ensure_branch(settings)
    for attempt in range(6):
        data, sha = _read(settings)
        m = data.setdefault(month(), {"chars": 0, "runs": []})
        m["chars"] = int(m.get("chars", 0)) + int(chars)
        m.setdefault("runs", []).append({
            "at": datetime.now(timezone.utc).replace(microsecond=0).isoformat(), "chars": int(chars),
            "source": source, "run": os.environ.get("GITHUB_RUN_ID", "local")})
        m["runs"] = m["runs"][-500:]
        body = {"message": f"tts usage +{chars} ({source})", "branch": BRANCH,
                "content": base64.b64encode((json.dumps(data, indent=1, ensure_ascii=False) + "\n").encode()).decode()}
        if sha:
            body["sha"] = sha
        r = requests.put(f"{API}/repos/{settings.github_repo}/contents/{FILE}", headers=_h(settings),
                         json=body, timeout=30)
        if r.status_code in (200, 201):
            return m["chars"]
        if r.status_code in (409, 422):  # someone else wrote in between: read again
            time.sleep(1 + attempt)
            continue
        raise UsageError(f"cannot update usage counter: HTTP {r.status_code}")
    raise UsageError("usage counter busy, update failed after 6 tries")
