"""Series dialogue voices: one WAV per line, a different Turkish voice per character.

Google Cloud TTS (Chirp 3 HD, 1M free characters a month) reads every line. When a
free Gemini key is available, the acted Gemini voice of the same name is tried too,
because it follows a stage direction ("angry", "whispering"); a refusal there is fine.

Usage: python series/voices.py <episode.json> <out_dir>
Writes <line id>.wav, <line id>-alt.wav, optional <line id>-act.wav and voices.json.
"""
from __future__ import annotations

import base64
import io
import json
import os
import sys
import time
import wave
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from studio import google_auth, usage  # noqa: E402
from studio.config import load  # noqa: E402

SR = 24000
TTS_URL = "https://texttospeech.googleapis.com/v1/text:synthesize"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta"
MAX_CHARS_PER_RUN = 10_000


def write_wav(path: Path, pcm: bytes, rate: int = SR) -> float:
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(rate)
        wf.writeframes(pcm)
    return len(pcm) / 2 / rate


def chirp(s, auth, text: str, voice: str, rate: float) -> bytes:
    body = {
        "input": {"text": text},
        "voice": {"languageCode": "tr-TR", "name": f"tr-TR-Chirp3-HD-{voice}"},
        "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": SR, "speakingRate": rate},
    }
    r = requests.post(TTS_URL, params=auth.params, headers=auth.headers, json=body, timeout=90)
    if r.status_code != 200:
        raise RuntimeError(f"Google TTS HTTP {r.status_code}: {google_auth.mask(r.text[:300], s)}")
    with wave.open(io.BytesIO(base64.b64decode(r.json()["audioContent"]))) as wf:
        return wf.readframes(wf.getnframes())


def gemini_models(key: str) -> list[str]:
    r = requests.get(f"{GEMINI_URL}/models", headers={"x-goog-api-key": key}, params={"pageSize": 200}, timeout=30)
    if r.status_code != 200:
        return []
    return [m["name"] for m in r.json().get("models", []) if "tts" in m["name"]]


def gemini_line(key: str, model: str, line: dict, voice: str) -> tuple[int, bytes | str]:
    prompt = f"Türkçe bir dizi sahnesi. Şu repliği doğal günlük konuşmayla, {line['style']} söyle: {line['text']}"
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {
            "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}},
    }
    r = requests.post(f"{GEMINI_URL}/{model}:generateContent", headers={"x-goog-api-key": key}, json=body, timeout=120)
    if r.status_code != 200:
        return r.status_code, r.text[:300].replace(key, "***")
    try:
        return 200, base64.b64decode(r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
    except (KeyError, IndexError):
        return 0, "no audio in the answer"


def main() -> int:
    episode = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    s = load()
    if not s.tts_enabled:
        raise SystemExit("STUDIO_TTS_ENABLED is not true: Google synthesis refused")
    lines, voices = episode["lines"], episode["voices"]
    planned = 2 * sum(len(ln["text"]) for ln in lines)
    used = usage.used_this_month(s)
    # The shared counter covers all voices; Chirp's own free tier is 1M a month.
    if planned > MAX_CHARS_PER_RUN or used + planned > 900_000:
        raise SystemExit(f"{used} + {planned} characters could leave the free tier; refused")
    auth = google_auth.resolve(s)
    report, billed = {"lines": {}, "gemini": {}}, 0
    try:
        for ln in lines:
            v = voices[ln["who"]]
            for kind, suffix in (("name", ""), ("alt", "-alt")):
                pcm = chirp(s, auth, ln["text"], v[kind], v["rate"])
                billed += len(ln["text"])
                report["lines"][ln["id"] + suffix] = round(write_wav(out / f"{ln['id']}{suffix}.wav", pcm), 3)
    finally:
        if billed:
            usage.add(s, billed, "series-voices")
    report["billed_chars"] = billed

    key = os.environ.get("GEMINI_API_KEY", "")
    models = gemini_models(key) if key else []
    report["gemini"]["models"] = models
    log = report["gemini"]["log"] = []
    exhausted: set[str] = set()
    for ln in sorted(lines, key=lambda x: -len(x["style"])) if models else []:
        for model in [m for m in models if m not in exhausted]:
            code, data = gemini_line(key, model, ln, voices[ln["who"]]["name"])
            if code == 429 and "PerDay" not in data:
                time.sleep(35)
                code, data = gemini_line(key, model, ln, voices[ln["who"]]["name"])
            if code == 200:
                report["lines"][ln["id"] + "-act"] = round(write_wav(out / f"{ln['id']}-act.wav", data), 3)
                log.append([ln["id"], model, 200])
                time.sleep(7)
                break
            log.append([ln["id"], model, code, data])
            if code in (400, 403, 404, 429):
                exhausted.add(model)
    (out / "voices.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
