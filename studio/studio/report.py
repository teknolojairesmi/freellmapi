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
    "qc_passed": "kalite kontrol geçti, yayın sırasında", "approved": "onaylandı", "scheduled": "planlandı",
    "published": "yayınlandı", "failed": "üretim BAŞARISIZ",
    "stocked": "STOKTA, yayına hazır (yayını siz yapacaksınız)",
    "rejected": "stoklanmadı: başlık/açıklama/hashtag kurallarına uymadı",
}
POST_TR = {"pending": "gönderiliyor", "scheduled": "planlandı", "published": "yayınlandı", "error": "HATA",
           "dry_run": "deneme (gönderilmedi)", "gave_up": "HATA, 3 denemede yayınlanamadı",
           "queued": "yayın saatini bekliyor", "uncertain": "BELİRSİZ, platformda kontrol et (otomatik tekrar yok)",
           "stocked": "STOKTA, yayına hazır (yayını siz yapacaksınız)",
           "rejected": "stoklanmadı: başlık/açıklama/hashtag kurallarına uymadı",
           "private_locked": "YÜKLENDİ ama YouTube gizli tutuyor (yayınlanmadı)",
           "uploaded": "yüklendi, herkese açık olduğu henüz doğrulanmadı"}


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
    from .scheduler import QUOTA
    target = QUOTA.get(settings.engine, 0) if settings.engine else sum(QUOTA.values())
    lines.append(f"Üretim: {len(vids)}/{target} video (teknoloji {tech}, komedi {comedy})")
    published = sum(1 for v in vids for p in ledger.conn.execute(
        "SELECT status FROM posts WHERE video_id=?", (v["id"],)) if p["status"] == "published")
    failed = sum(1 for v in vids for p in ledger.conn.execute(
        "SELECT status FROM posts WHERE video_id=?", (v["id"],)) if p["status"] in ("error", "gave_up"))
    lines.append(f"Yayın: {published} platform gönderisi yayınlandı (platformun onayladığı), {failed} başarısız")
    lines.append("")
    for v in vids:
        lines.append(f"## {v['id']}")
        lines.append(f"- Konu: {v['topic']}")
        try:
            yt = json.loads(v["script_json"]).get("captions", {}).get("youtube", {}).get("title")
        except ValueError:
            yt = None
        if yt:
            lines.append(f"- Başlık: {yt}")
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
    from . import platforms
    from .publisher import posts_this_month
    queued = [v for v in ledger.videos("qc_passed") + ledger.videos("approved")
              if not settings.engine or v["engine"] == settings.engine]
    lines.append("## Yayın bağlantıları ve kuyruk")
    if settings.publisher == "direct":
        for pl in settings.platforms:
            ok = platforms.configured(settings, pl)
            lines.append(f"- {pl}: {'resmî API bağlı' if ok else '⚠️ bağlı değil, bu platforma yayın yapılmıyor'}")
    else:
        used = posts_this_month(settings, ledger)
        lines.append(f"- Metricool ücretsiz plan: bu ay {used}/{settings.monthly_post_limit} gönderi kullanıldı")
        if used >= settings.monthly_post_limit:
            lines.append("- ⚠️ UYARI: ücretsiz limit doldu. Yeni videolar sırada bekliyor, ücretli işlem başlatılmadı.")
        if not settings.metricool_token:
            lines.append("- ⚠️ Metricool yayın bağlantısı yok: videolar güvenle saklanıyor, yayın yapılmıyor.")
    lines.append(f"- Kalite kontrolden geçmiş, henüz gerçek yayına planlanmamış video: {len(queued)}")
    unsure = ledger.posts("uncertain")
    if unsure:
        lines.append(f"- ⚠️ {len(unsure)} gönderinin sonucu belirsiz; platformda kontrol edilmeli: "
                     + ", ".join(f"{p['video_id']}/{p['platform']}" for p in unsure[:10]))
    lines.append("")
    lines.append("## Performans")
    lines.append("- İzlenme ve etkileşim verileri henüz okunmuyor; platform bağlantıları kurulunca eklenecek. "
                 "Tahmini rakam yazılmıyor.")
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
