"""Daily production and publishing report (Markdown, Turkish)."""
from __future__ import annotations

import json
from datetime import datetime
from zoneinfo import ZoneInfo

from . import costs
from .config import ENGINE_LABEL, Settings
from .db import Ledger

STATUS_TR = {
    "scripted": "senaryo hazır", "rendered": "render edildi", "qc_failed": "kalite kontrolden KALDI",
    "qc_passed": "kalite kontrol geçti, onay bekliyor", "approved": "onaylandı", "scheduled": "planlandı",
    "published": "yayınlandı", "failed": "üretim BAŞARISIZ",
}
POST_TR = {"pending": "gönderiliyor", "scheduled": "planlandı", "published": "yayınlandı", "error": "HATA",
           "dry_run": "deneme (gönderilmedi)"}


def daily(settings: Settings, ledger: Ledger, day: str | None = None) -> str:
    day = day or datetime.now(ZoneInfo(settings.timezone)).strftime("%Y%m%d")
    vids = ledger.videos_created_on(day)
    if settings.engine:
        vids = [v for v in vids if v["engine"] == settings.engine]
        title = f"# {ENGINE_LABEL[settings.engine]} günlük rapor {day[:4]}-{day[4:6]}-{day[6:]}"
    else:
        title = f"# Günlük rapor {day[:4]}-{day[4:6]}-{day[6:]}"
    lines = [title, ""]
    tech = sum(1 for v in vids if v["engine"] == "tech")
    comedy = sum(1 for v in vids if v["engine"] == "comedy")
    if settings.engine:
        lines.append(f"Üretim: {len(vids)}/1 video")
    else:
        lines.append(f"Üretim: {len(vids)}/2 video (Motor A komedi {comedy}/1, Motor B teknoloji {tech}/1)")
    lines.append("")
    for v in vids:
        lines.append(f"## {v['id']}")
        lines.append(f"- Konu: {v['topic']}")
        lines.append(f"- Durum: {STATUS_TR.get(v['status'], v['status'])}")
        if v["qc_report"]:
            q = json.loads(v["qc_report"])
            if q.get("problems"):
                lines.append(f"- QC sorunları: {'; '.join(q['problems'])}")
        for p in ledger.conn.execute("SELECT * FROM posts WHERE video_id=? ORDER BY platform", (v["id"],)):
            link = f" — {p['public_link']}" if p["public_link"] else ""
            err = f" — {p['detailed_status'] or p['last_error']}" if p["status"] == "error" else ""
            lines.append(f"- {p['platform']}: {POST_TR.get(p['status'], p['status'])} "
                         f"({p['scheduled_for'] or '-'}){link}{err}")
        lines.append("")
    errors = [e for e in ledger.events_since(f"{day[:4]}-{day[4:6]}-{day[6:]}") if e["level"] == "error"]
    if errors:
        lines.append("## Hatalar")
        lines += [f"- {e['video_id'] or '-'}: {e['message']}" for e in errors[-20:]]
        lines.append("")
    c = costs.summary(ledger)
    lines.append("## Bu ayın maliyeti")
    lines.append(f"- Google TTS: {int(c['google_tts_chars']):,} karakter "
                 f"(ücretsiz kota {settings.google_tts_free_chars_month:,})")
    lines.append(f"- Runway: {c['runway_credits']:.0f} kredi")
    lines.append(f"- Toplam: ${c['usd']:.2f}")
    mode = "AÇIK" if ledger.get_setting("auto_publish_approved_by_user") == "yes" and settings.auto_publish else "KAPALI (her video onay bekler)"
    lines.append(f"\nOtomatik yayın modu: {mode}")
    return "\n".join(lines) + "\n"
