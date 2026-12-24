"""Listening check for series voices with the free Gemini key (audio in, JSON out).

Usage: python series/voice_check.py <request.json> <episode.json> <voices_dir>
request.json: {"retry": [line ids read again by the acted voice], "check": true}
Writes check.json: transcript, extra words, naturalness and the better take for every line.
"""
from __future__ import annotations

import base64
import json
import os
import sys
import time
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
from voices import GEMINI_URL, write_wav  # noqa: E402

TTS_MODELS = ["models/gemini-2.5-flash-preview-tts", "models/gemini-3.8-flash-tts", "models/gemini-3.8-flash-lite-tts", "models/gemini-3.1-flash-tts-preview"]
EARS = ["gemini-3.8-flash", "gemini-3.5-flash", "gemini-3.5-flash-lite", "gemini-2.5-flash"]


def ask(key: str, model: str, body: dict, wait: int = 110) -> tuple[int, dict | str]:
    name = model if model.startswith("models/") else f"models/{model}"
    try:
        r = requests.post(f"{GEMINI_URL}/{name}:generateContent", headers={"x-goog-api-key": key}, json=body, timeout=wait)
    except requests.RequestException as exc:
        return 0, type(exc).__name__
    return (200, r.json()) if r.status_code == 200 else (r.status_code, r.text[:900].replace(key, "***"))


def reread(key: str, line: dict, voice: str, out: Path) -> list:
    log = []
    for model in TTS_MODELS:
        body = {"contents": [{"parts": [{"text": f"Say in Turkish, tone: {line['style']}: {line['text']}"}]}],
                "generationConfig": {"responseModalities": ["AUDIO"], "speechConfig": {
                    "voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}}
        code, data = ask(key, model, body)
        try:
            pcm = base64.b64decode(data["candidates"][0]["content"]["parts"][0]["inlineData"]["data"]) if code == 200 else b""
        except (KeyError, IndexError):
            pcm = b""
        log.append([line["id"], model, code, round(len(pcm) / 48000, 2)])
        # a take far longer than normal speech has read the stage direction aloud
        if pcm and len(pcm) / 48000 < 1.6 + 0.1 * len(line["text"]):
            write_wav(out / f"{line['id']}-act.wav", pcm)
            break
        time.sleep(6)
    return log


def listen(key: str, who: str, lines: list[dict], out: Path) -> dict | str:
    parts = [{"text": (
        f"Bir Türkçe animasyonda '{who}' karakterinin replikleri. Her replik için iki kayıt var: ANA ve ACT. "
        "Her kaydı dikkatle dinle. JSON döndür: {\"lines\": [{\"id\", \"ana_metin\" (duyduğun söz, aynen), \"act_metin\", "
        "\"act_fazla_soz\" (metinde olmayan sözler, yoksa boş), \"ana_dogallik\" (1-10), \"act_dogallik\" (1-10), "
        "\"act_telaffuz_hatasi\" (varsa), \"iyi\": \"ana\"|\"act\"}], \"act_ayni_kisi\": true|false (ACT kayıtlarının hepsi aynı "
        "kişinin sesi gibi mi), \"act_farkli_duyulanlar\": [id], \"ana_ayni_kisi\": true|false, \"not\": \"...\"}")}]
    for ln in lines:
        parts.append({"text": f"id={ln['id']} | beklenen metin: {ln['text']} | istenen duygu: {ln['style']}"})
        for label, suffix in (("ANA", ""), ("ACT", "-act")):
            f = out / f"{ln['id']}{suffix}.wav"
            if f.exists():
                parts += [{"text": f"{label}:"}, {"inlineData": {"mimeType": "audio/wav", "data": base64.b64encode(f.read_bytes()).decode()}}]
    body = {"contents": [{"parts": parts}], "generationConfig": {"responseMimeType": "application/json", "temperature": 0}}
    last: dict | str = "no model"
    for model in EARS:
        code, data = ask(key, model, body)
        if code == 200:
            try:
                return {"model": model, **json.loads(data["candidates"][0]["content"]["parts"][-1]["text"])}
            except (KeyError, IndexError, ValueError) as exc:
                last = f"{model}: unreadable answer ({exc})"
        else:
            last = f"{model}: {code} {data}"
        time.sleep(5)
    return last


def main() -> int:
    req = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    ep = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))
    out = Path(sys.argv[3])
    key = os.environ["GEMINI_API_KEY"]
    report: dict = {"retry": [], "check": {}}
    for ln in ep["lines"]:
        if ln["id"] in req.get("retry", []):
            report["retry"] += reread(key, ln, ep["voices"][ln["who"]]["name"], out)
            time.sleep(7)
    if req.get("check"):
        for who in ep["voices"]:
            mine = [ln for ln in ep["lines"] if ln["who"] == who]
            report["check"][who] = [listen(key, who, mine[i:i + 6], out) for i in range(0, len(mine), 6)]
    (out / "check.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
