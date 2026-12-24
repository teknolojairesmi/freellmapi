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
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from voice_check import EARS, TTS_MODELS, ask  # noqa: E402
from voices import chirp, write_wav  # noqa: E402

from studio import google_auth, usage  # noqa: E402
from studio.config import load  # noqa: E402


def script(who: dict, lines: list[dict]) -> str:
    notes = "\n".join(f"{i}. {ln['style']}" for i, ln in enumerate(lines, 1))
    text = "\n\n[long pause]\n\n".join(ln["text"] for ln in lines)
    return (f"# AUDIO PROFILE\n{who['profile']}\n\n# DIRECTOR'S NOTES\nRealistic Turkish TV comedy, close microphone, natural everyday "
            f"speech, no announcer tone. One actor, one unchanged voice from start to end. Leave two seconds of silence between lines. "
            f"Mood of each line, never read aloud:\n{notes}\n\n# TRANSCRIPT (read only this)\n{text}")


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
        log.append([model, code, round(len(pcm) / 48000, 1), "" if code == 200 else str(data)[:160]])
        if pcm:
            return model, pcm, log
        if code in (400, 403, 404, 429):
            dead.add(model)
    return "", b"", log


def hear(key: str, who: dict, lines: list[dict], wav: Path) -> dict | str:
    want = "\n".join(f"{ln['id']}: {ln['text']}" for ln in lines)
    ask_for = (
        "Bu kayıtta bir oyuncu aşağıdaki replikleri sırayla okuyor. Eleştirel bir ses yönetmeni gibi dinle. Yazım bilerek peltek olabilir. "
        "JSON döndür: {\"lines\":[{\"id\",\"start\":saniye,\"end\":saniye,\"heard\":\"duyduğun söz aynen\",\"natural\":1-10,\"problem\":\"robotik / "
        "incelme / yutulan hece / yabancı aksan gibi sorun, yoksa boş\"}],\"same_person\":true|false,\"different_ids\":[],\"extra_words\":\"metinde "
        f"olmayan sözler\",\"turkish_diction\":1-10,\"acting\":1-10,\"note\":\"\"}}\n\n{want}")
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
        v, lines = ep["voices"][who], [ln for ln in ep["lines"] if ln["who"] == who]
        for n in range(1, v.get("takes", 1) + 1):
            model, pcm, log = part(key, v, lines, dead, None)
            report["log"].append([who, n, log])
            print(who, n, log, flush=True)
            if not pcm:
                break
            report["takes"][f"{who}-{n}"] = {"model": model, "seconds": round(write_wav(out / f"{who}-{n}.wav", pcm), 2)}

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(record, ep["voices"]))
    save = lambda: (out / "cast.json").write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")  # noqa: E731
    save()

    def check(name: str) -> None:
        who = name.rsplit("-", 1)[0]
        report["takes"][name]["heard"] = hear(key, ep["voices"][who], [ln for ln in ep["lines"] if ln["who"] == who], out / f"{name}.wav")

    with ThreadPoolExecutor(3) as pool:
        list(pool.map(check, list(report["takes"])))
    save()
    print(json.dumps(report, ensure_ascii=False)[-2500:])
    return 0


if __name__ == "__main__":
    sys.exit(main())
