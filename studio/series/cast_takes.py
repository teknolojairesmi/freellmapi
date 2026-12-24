"""Whole-part voice takes: every character reads all of their lines in ONE go.

One request per character keeps the voice, pitch and room the same in calm, angry and
whispered lines (separate requests drift). Chirp 3 HD reads the same lines as a spare.

Usage: python series/cast_takes.py <kadro.json> <out_dir>
Writes <who>-<n>.wav (all lines, long pauses between them), chirp/<line id>.wav and cast.json
with what a listening model heard in every take.
"""
from __future__ import annotations

import base64
import json
import os
import re
import shutil
import sys
import time
import wave
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import voice_clean  # noqa: E402
from voice_check import EARS, TTS_MODELS, ask  # noqa: E402
from voices import chirp, write_wav  # noqa: E402

from studio import google_auth, usage  # noqa: E402
from studio.config import load  # noqa: E402


def script(who: dict, lines: list[dict]) -> str:
    """Short direction in front; long numbered notes were read aloud by the 3.8 models."""
    text = "\n\n".join(ln["text"] for ln in lines)
    return (f"{who['profile']} Say only the Turkish lines below, one after another, with two seconds of silence after each line. Same voice, same "
            f"microphone and same energy from the first line to the last:\n\n{text}")


def quota(data) -> str:
    """Which limit was hit: the quota ids at the end of a 429 answer."""
    ids = re.findall(r'"quotaId": "([^"]+)"', str(data)) or re.findall(r"Quota exceeded for metric: [^\\]+", str(data))
    return "; ".join(ids) or str(data)[:200]


def part(key: str, who: dict, lines: list[dict], dead: set, prefer: str | None) -> tuple[str, bytes, list]:
    log = []
    for model in sorted((m for m in TTS_MODELS if m not in dead), key=lambda m: m != prefer):
        body = {"contents": [{"parts": [{"text": script(who, lines)}]}],
                "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {
                    "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": who["name"]}}}}}
        code, data = ask(key, model, body, 280)
        if code == 429 and "PerDay" not in str(data):
            time.sleep(40)
            code, data = ask(key, model, body, 280)
        try:
            pcm = base64.b64decode(data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]) if code == 200 else b""
        except (KeyError, IndexError):
            pcm = b""
        log.append([model, code, round(len(pcm) / 48000, 1), "" if code == 200 else quota(data)])
        if pcm:
            return model, pcm, log
        if code in (400, 403, 404, 429):
            dead.add(model)
    return "", b"", log


def hear(key: str, wav: Path) -> dict | str:
    """Blind: the listener is not told what should have been said."""
    ask_for = (
        "Bu kayıtta tek bir oyuncu arka arkaya kısa Türkçe replikler okuyor. Ne söylemesi gerektiğini bilmiyorsun, sadece duyduğunu yaz. Sert bir ses "
        "yönetmeni ol. Peltek ya da yanlış söylenen kelimeleri düzeltme, duyulduğu gibi yaz. JSON döndür: {\"lines\":[{\"start\":saniye,\"end\":saniye,"
        "\"heard\":\"...\",\"natural\":1-10,\"problem\":\"robotik / sesin incelmesi / yutulan hece / yabancı aksan / çok hızlı gibi sorun, yoksa boş\"}],"
        "\"same_person\":true|false,\"different_at\":[saniye],\"turkish_diction\":1-10,\"acting\":1-10,\"note\":\"\"}")
    body = {"contents": [{"parts": [{"text": ask_for}, {"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(wav.read_bytes()).decode()}}]}],
            "generationConfig": {"responseMimeType": "application/json", "temperature": 0}}
    last: dict | str = "no model"
    for model in EARS:
        code, data = ask(key, model, body)
        if code == 200:
            try:
                return {"model": model, **json.loads(data["candidates"][0]["content"]["parts"][-1]["text"])}
            except (KeyError, IndexError, ValueError, TypeError) as exc:
                last = f"{model}: unreadable answer ({type(exc).__name__})"
        else:
            last = f"{model}: {code} {str(data)[:120]}"
        time.sleep(4)
    return last


def join_cuts(src: Path, cuts: dict, dst: Path) -> None:
    """The pieces the film uses, one second apart, so the listener judges what the viewer will hear."""
    with wave.open(str(src)) as r:
        rate, wide = r.getframerate(), r.getsampwidth() * r.getnchannels()
        pcm = r.readframes(r.getnframes())
        with wave.open(str(dst), "wb") as w:
            w.setparams(r.getparams())
            for start, end in cuts.values():
                w.writeframes(pcm[int(start * rate) * wide:int(end * rate) * wide] + bytes(rate * wide))


def main() -> int:
    ep = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out = Path(sys.argv[2])
    (out / "chirp").mkdir(parents=True, exist_ok=True)
    key, s = os.environ["GEMINI_API_KEY"], load()
    report: dict = {"takes": {}, "log": []}
    if ep.get("chirp", True):
        planned = sum(len(ln["text"]) for ln in ep["lines"])
        used = usage.used_this_month(s)
        if not s.tts_enabled or planned > 10_000 or used + planned > 900_000:
            raise SystemExit("Google synthesis refused (switch off or free tier at risk)")
        auth, billed = google_auth.resolve(s), 0
        try:
            for ln in ep["lines"]:
                write_wav(out / "chirp" / f"{ln['id']}.wav", chirp(s, auth, ln["text"], ep["voices"][ln["who"]]["name"], 1.0))
                billed += len(ln["text"])
        finally:
            if billed:
                usage.add(s, billed, "series-voices")
        report["billed_chars"] = billed
    dead: set = set()

    def record(who: str) -> None:
        if not ep["voices"][who].get("takes", 1):
            return
        v, lines = ep["voices"][who], [ln for ln in ep["lines"] if ln["who"] == who]
        order = v.get("models") or [None]
        for n in range(1, v.get("takes", 1) + 1):
            model, pcm, log = part(key, v, lines, dead, order[(n - 1) % len(order)])
            report["log"].append([who, n, log])
            print(who, n, log, flush=True)
            if not pcm:
                break
            report["takes"][f"{who}-{n}"] = {"model": model, "seconds": round(write_wav(out / f"{who}-{n}.wav", pcm), 2)}

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(record, ep["voices"]))
    save = lambda: (out / "cast.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")  # noqa: E731
    for name in ep.get("recheck", []):  # earlier takes, unpacked next to this one by the workflow
        if (out.parent / "once" / f"{name}.wav").exists():
            cuts = ep.get("cuts", {}).get(name)  # only the chosen pieces of the take: {line id: [start, end]}
            if cuts:
                join_cuts(out.parent / "once" / f"{name}.wav", cuts, out / f"once-{name}.wav")
                if ep.get("clean"):  # as in the film
                    voice_clean.clean(out / f"once-{name}.wav", out / f"once-{name}.wav")
            else:
                shutil.copy(out.parent / "once" / f"{name}.wav", out / f"once-{name}.wav")
            report["takes"][f"once-{name}"] = {"model": "earlier", "seconds": 0}
    save()

    def check(name: str) -> None:
        report["takes"][name]["heard"] = hear(key, out / f"{name}.wav")

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(check, list(report["takes"])))
    save()
    print(json.dumps(report, ensure_ascii=False)[-2500:])
    return 0


if __name__ == "__main__":
    sys.exit(main())
