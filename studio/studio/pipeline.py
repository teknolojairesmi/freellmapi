"""Production pipeline: script -> voice -> sound design -> render -> QC -> delivery pack."""
from __future__ import annotations

import hashlib
import json
import os
import traceback
import zlib
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np

from . import audio, costs, qc, subtitles, tts, usage
from .config import Settings
from .db import Ledger
from .render_tech import ACCENTS, Segment, TechRenderer, Timeline
from .script import PLATFORMS, render_caption, slugify, topic_key, validate

LEAD_IN = 0.3
SCENE_TAIL = 0.15   # fast cuts: high-tempo Shorts
CTA_LEN = 2.8
HOOK_LEN = 1.9


def new_video_id(settings: Settings, ledger: Ledger, engine: str, topic: str) -> str:
    day = datetime.now(ZoneInfo(settings.timezone)).strftime("%Y%m%d")
    n = 1 + sum(1 for v in ledger.videos_created_on(day) if v["engine"] == engine)
    return f"{day}-{engine}-{n:02d}-{slugify(topic, 32)}"


def register(settings: Settings, ledger: Ledger, script: dict) -> str:
    engine = script["engine"]
    if settings.engine and engine != settings.engine:
        raise ValueError(f"this run is engine '{settings.engine}', script is '{engine}' (engines are kept separate)")
    problems = validate(script, engine)
    if problems:
        raise ValueError("script invalid: " + "; ".join(problems))
    key = topic_key(script["topic"])
    if ledger.topic_used(engine, key):
        raise ValueError(f"topic already produced: {script['topic']}")
    vid = new_video_id(settings, ledger, engine, script["topic"])
    ledger.add_video(vid, engine, script["topic"], key, script)
    est = costs.estimate(settings, ledger, script)
    ledger.add_cost(est["service"], est["units"], est["unit"], est["usd"], video_id=vid, estimated=True)
    ledger.log("info", "registered", vid, {"estimate": est})
    return vid


def video_dir(settings: Settings, video_id: str) -> Path:
    d = settings.output_dir / video_id[:8] / video_id
    d.mkdir(parents=True, exist_ok=True)
    return d


def _stat_of(sc: dict) -> str:
    """A short number/value for the scene's big counter ("250 KG", "%80"); else nothing."""
    v = str(sc.get("stat") or "").strip()
    return v if 0 < len(v) <= 12 and any(ch.isdigit() for ch in v) else ""


def _compare_of(sc: dict) -> tuple[str, str] | None:
    v = sc.get("compare")
    if isinstance(v, (list, tuple)) and len(v) == 2 and all(isinstance(x, str) and 0 < len(x.strip()) <= 18 for x in v):
        return (v[0].strip(), v[1].strip())
    return None


def produce_tech(settings: Settings, ledger: Ledger, video_id: str) -> dict:
    row = ledger.get_video(video_id)
    script = json.loads(row["script_json"])
    out = video_dir(settings, video_id)
    (out / "script.json").write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")

    if settings.tts_provider == "google":
        guard_google_cost(settings, ledger, script)
    voice_engine = tts.provider(settings)
    seed = zlib.crc32(video_id.encode())
    rng = np.random.default_rng(seed)

    # 1) Voice per scene and timeline.
    t = LEAD_IN
    segs: list[Segment] = []
    voice_parts: list[tuple[float, np.ndarray]] = []
    all_chunks: list[tts.Chunk] = []
    billed = 0
    accents = list(ACCENTS)
    try:
        for i, sc in enumerate(script["scenes"]):
            sv, fresh = cached_scene_voice(settings, voice_engine, sc["narration"])
            if fresh:
                billed += sv.characters
            voice_parts.append((t, sv.audio))
            for c in sv.chunks:
                all_chunks.append(tts.Chunk(c.text, t + c.start, t + c.end))
            start, t = t, t + sv.duration + SCENE_TAIL
            accent = ACCENTS.get(sc.get("accent", ""), ACCENTS[accents[i % len(accents)]])
            segs.append(Segment(start if i else 0.0, t, sc["onscreen"], accent,
                                Path(out / sc["image"]) if sc.get("image") else None, i,
                                stat=_stat_of(sc), compare=_compare_of(sc)))
    finally:
        # Record what Google actually billed even if a later scene failed.
        if settings.tts_provider == "google" and billed:
            record_google_chars(settings, ledger, billed, video_id)
    cta_start = t
    duration = cta_start + CTA_LEN
    if duration < 30.5:  # keep within the 30-60 s window by holding the end card longer
        duration = 30.5
    segs[-1].end = duration


    # 2) Subtitles (mandatory for tech).
    subtitles.write_srt(out / "subtitles.srt", all_chunks)
    subtitles.write_ass(out / "subtitles.ass", all_chunks)

    # 3) Sound design.
    n = int(duration * audio.SR) + audio.SR
    voice = np.zeros(n, dtype=np.float32)
    for start, a in voice_parts:
        audio.place(voice, a, start)
    # Float seconds -> samples can round one sample short; always match the voice track.
    bed = audio.fit(audio.ambience(rng, n / audio.SR), n)
    bed = audio.duck(bed, voice, 0.55)
    sfx = np.zeros(n, dtype=np.float32)
    audio.place(sfx, audio.impact(), 0.0, 0.9)
    audio.place(sfx, audio.riser(1.2), HOOK_LEN - 1.2, 0.6)
    beats = [s.start for s in segs[1:]] + [HOOK_LEN, cta_start]
    for b in beats:
        audio.place(sfx, audio.whoosh(rng), b - 0.3, 0.8)
        audio.place(sfx, audio.glitch(rng), b, 0.6)
    audio.place(sfx, audio.impact(0.6), cta_start, 0.5)
    audio.place(sfx, audio.sub_drop(), 0.0, 0.7)            # bass hit under the hook
    audio.place(sfx, audio.riser(0.9), cta_start - 0.9, 0.45)
    audio.place(sfx, audio.sub_drop(0.9), cta_start, 0.5)   # bass hit on the call to action
    for s in segs:
        for k in range(len(s.onscreen.split())):
            audio.place(sfx, audio.tick(1400 + 120 * k), max(s.start, HOOK_LEN) + k * 0.09, 0.35)
    for c in all_chunks[1:]:   # a soft tick on every caption pop keeps the rhythm
        audio.place(sfx, audio.tick(2200), c.start, 0.12)
    sfx = audio.duck(sfx, voice, 0.45)  # effects never mask the narration
    mix = voice * 1.0 + bed * 0.55 + sfx * 0.7
    audio.write_wav(out / "voice.wav", voice)
    audio.write_wav(out / "mix_raw.wav", mix)
    audio.loudnorm_file(out / "mix_raw.wav", out / "mix.wav")
    (out / "mix_raw.wav").unlink(missing_ok=True)

    # 4) Render.
    tl = Timeline(duration=duration, segments=segs, hook=script["hook"], hook_end=HOOK_LEN,
                  cta=script["cta"], cta_start=cta_start, seed=seed % 1000,
                  beats=sorted(set([s.start for s in segs[1:]] + [cta_start])),
                  style=script.get("style") or "neon",
                  pops=[c.start for c in all_chunks])
    r = TechRenderer(tl)
    r.render(out / "final.mp4", out / "mix.wav", out / "subtitles.ass")
    r.cover(out / "cover.jpg", script["titles"][0])

    # 5) QC.
    report = qc.check(out / "final.mp4", need_subs=True, subtitle_path=out / "subtitles.srt")
    status = "qc_passed" if report["ok"] else "qc_failed"
    ledger.update_video(video_id, status=status, video_path=str(out / "final.mp4"),
                        cover_path=str(out / "cover.jpg"), subtitle_path=str(out / "subtitles.srt"),
                        duration_s=report["duration"], qc_report=json.dumps(report, ensure_ascii=False))
    ledger.log("info" if report["ok"] else "warn", f"rendered ({status})", video_id, report)
    write_delivery(out, video_id, script, report)
    return report


class CostGuardError(RuntimeError):
    pass


def shared_month_chars(settings: Settings, ledger: Ledger) -> int:
    """Characters used this month by ALL workflows (shared counter), never less than this ledger."""
    own = int(ledger.month_units("google_tts", costs.month_prefix()))
    if usage.available(settings):
        try:
            return max(usage.used_this_month(settings), own)
        except usage.UsageError as exc:
            if settings.tts_free_only:
                raise CostGuardError(f"shared usage counter unreadable ({exc}); nothing sent") from exc
            return own
    if settings.tts_free_only and os.environ.get("GITHUB_ACTIONS") == "true":
        raise CostGuardError("GITHUB_TOKEN missing, shared usage counter unavailable; nothing sent")
    return own


def guard_google_cost(settings: Settings, ledger: Ledger, script: dict) -> None:
    """Refuse before any request if the voice-over could cost money."""
    est = costs.estimate(settings, ledger, script)
    if est["units"] > settings.tts_max_chars_per_video:
        raise CostGuardError(f"voice-over estimate {est['units']} chars exceeds the per-video limit "
                             f"{settings.tts_max_chars_per_video}; nothing sent")
    used = shared_month_chars(settings, ledger)
    if settings.tts_free_only and used + est["units"] > settings.tts_monthly_cap:
        ledger.log("error", f"Google TTS aylık güvenlik sınırı: {used:,} + {est['units']:,} > "
                            f"{settings.tts_monthly_cap:,} karakter; üretim durduruldu")
        raise CostGuardError(f"monthly cap: {used} used + {est['units']} would pass {settings.tts_monthly_cap}; "
                             f"nothing sent (free-only mode)")
    if settings.tts_free_only and est["usd"] > 0:
        raise CostGuardError("voice-over would exceed the monthly free tier; nothing sent (free-only mode)")


def record_google_chars(settings: Settings, ledger: Ledger, chars: int, video_id: str | None) -> None:
    usd = costs.tts_usd(settings, ledger, chars)
    ledger.add_cost("google_tts", chars, "chars", usd, video_id=video_id)
    if usage.available(settings):
        try:
            total = usage.add(settings, chars, f"{settings.engine or '-'}:{video_id}")
            ledger.log("info", f"Google TTS +{chars} karakter, bu ay toplam {total:,}", video_id)
        except usage.UsageError as exc:
            ledger.log("error", f"shared usage counter not updated: {exc}", video_id)


def cached_scene_voice(settings: Settings, engine, narration: str):
    """Same text + voice + speed -> reuse the audio: a retry is never billed twice."""
    key = hashlib.sha256(json.dumps([settings.tts_provider, settings.google_tts_voice, settings.google_tts_rate,
                                     narration], ensure_ascii=False).encode()).hexdigest()[:24]
    path = settings.data_dir / "tts-cache" / f"{key}.npz"
    if path.exists():
        z = np.load(path, allow_pickle=False)
        chunks = [tts.Chunk(str(tx), float(a), float(b)) for tx, a, b in zip(z["texts"], z["starts"], z["ends"])]
        return tts.SceneVoice(z["audio"], chunks, int(z["chars"])), False
    sv = engine.scene(narration)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez(path, audio=sv.audio, chars=np.array(sv.characters),
             texts=np.array([c.text for c in sv.chunks]), starts=np.array([c.start for c in sv.chunks]),
             ends=np.array([c.end for c in sv.chunks]))
    return sv, True


def produce(settings: Settings, ledger: Ledger, video_id: str, retries: int = 2) -> dict:
    row = ledger.get_video(video_id)
    engine = row["engine"]
    last_err = ""
    for attempt in range(1, retries + 2):
        try:
            if engine == "tech":
                return produce_tech(settings, ledger, video_id)
            from .comedy import produce_comedy
            return produce_comedy(settings, ledger, video_id)
        except CostGuardError as exc:
            ledger.log("error", f"cost guard: {exc}", video_id)
            ledger.update_video(video_id, status="failed")
            return {"ok": False, "problems": [str(exc)]}
        except Exception as exc:  # noqa: BLE001 - we log and retry everything
            last_err = f"{type(exc).__name__}: {exc}"
            ledger.log("error", f"production attempt {attempt} failed: {last_err}", video_id,
                       {"trace": traceback.format_exc()[-2000:]})
    ledger.update_video(video_id, status="failed")
    return {"ok": False, "problems": [last_err]}


def write_delivery(out: Path, video_id: str, script: dict, report: dict) -> None:
    """The 13-item delivery pack, as a readable Markdown file next to the video."""
    caps = script["captions"]
    lines = [f"# {video_id}", "",
             f"**1. Video fikri:** {script['idea']}", "",
             "**2. Başlık alternatifleri:**", *[f"- {t}" for t in script["titles"]], "",
             f"**3. Thumbnail fikri:** {script['thumbnail_idea']}", "",
             "**4. Sahne sahne senaryo:**"]
    for i, sc in enumerate(script["scenes"], 1):
        if script["engine"] == "tech":
            lines.append(f"{i}. **{sc['onscreen']}**: {sc['narration']}")
        else:
            lines.append(f"{i}. ({sc.get('duration', 5)} sn, {sc.get('camera', '')}) {sc['action']} "
                         f"| Mimik: {sc.get('expression', '')} | Replik: {sc.get('dialogue', '') or '-'} "
                         f"| SFX: {sc.get('sfx', '')}")
    lines += ["", "**5. Görsel üretim komutları:**", *[f"{i}. `{sc['visual_prompt']}`"
                                                       for i, sc in enumerate(script["scenes"], 1)], ""]
    if script["engine"] == "tech":
        lines += ["**6. Seslendirme metni:**", " ".join(sc["narration"] for sc in script["scenes"]), ""]
    else:
        lines += ["**6. Seslendirme / replikler:**",
                  " / ".join(sc.get("dialogue") or "-" for sc in script["scenes"]), ""]
    lines += [f"**7. Ses tasarımı:** {script['sound_design']}", "",
              "**8. Türkçe altyazı:** " + ("subtitles.srt (videoya gömülü)" if script["engine"] == "tech"
                                           else "Yok (komedi motoru altyazısız)"), "",
              f"**9. Final video:** final.mp4 ({report.get('duration', 0):.1f} sn, {report.get('size_mb')} MB, "
              f"{report.get('lufs')} LUFS) — QC: {'GEÇTİ' if report.get('ok') else 'KALDI: ' + '; '.join(report.get('problems', []))}",
              "",
              f"**10. YouTube:** {caps['youtube']['title']}", "", render_caption("youtube", caps["youtube"]),
              "", "Etiketler: " + ", ".join(caps["youtube"].get("tags", [])), "",
              "**11. Instagram:**", "", render_caption("instagram", caps["instagram"]), "",
              "**12. TikTok:**", "", render_caption("tiktok", caps["tiktok"]), ""]
    if "facebook" in caps:
        lines += ["**12b. Facebook Reels:**", "", render_caption("facebook", caps["facebook"]), ""]
    lines += ["**13. Yayın durumu:** henüz planlanmadı (onay bekliyor)"]
    (out / "delivery.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


__all__ = ["register", "produce", "video_dir", "PLATFORMS"]
