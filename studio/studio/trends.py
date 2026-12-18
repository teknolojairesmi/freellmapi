"""Light trend research: today's Turkish tech headlines from Google News RSS.

Fetched once per day and cached in the ledger so the same research is not repeated.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from datetime import datetime
from zoneinfo import ZoneInfo

import requests

from .config import Settings
from .db import Ledger

FEEDS = {
    "tech": ["https://news.google.com/rss/search?q=yapay+zeka+when:2d&hl=tr&gl=TR&ceid=TR:tr",
             "https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=tr&gl=TR&ceid=TR:tr"],
}


def notes(settings: Settings, ledger: Ledger, engine: str, limit: int = 15) -> str:
    if engine not in FEEDS:
        return ""
    day = datetime.now(ZoneInfo(settings.timezone)).strftime("%Y%m%d")
    key = f"trends:{engine}:{day}"
    cached = ledger.get_setting(key)
    if cached is not None:
        return cached
    titles: list[str] = []
    for url in FEEDS[engine]:
        try:
            r = requests.get(url, timeout=20, headers={"User-Agent": "studio-trends/1.0"})
            r.raise_for_status()
            for item in ET.fromstring(r.content).iter("item"):
                t = (item.findtext("title") or "").strip()
                if t and t not in titles:
                    titles.append(t)
        except Exception as exc:  # noqa: BLE001 - trends are optional
            ledger.log("warn", f"trend feed failed: {exc}")
    text = "\n".join(f"- {t}" for t in titles[:limit])
    ledger.set_setting(key, text)
    return text
