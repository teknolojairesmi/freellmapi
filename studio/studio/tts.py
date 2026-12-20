"""Turkish voice-over with subtitle timing.

Every provider returns, per scene, 48 kHz mono float audio plus the start/end
time of each subtitle chunk, so subtitles stay in sync with the voice.

- google : Google Cloud Text-to-Speech (v1beta1, SSML with <mark> timepoints,
           emphasis and pauses). Production voice.
- gateway: freellmapi's own /v1/audio/speech, one request per chunk.
- espeak : offline espeak-ng. Robotic; only for testing the pipeline for free.
"""
from __future__ import annotations

import base64
import html
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import requests

from . import google_auth
from .config import Settings

SR = 48000


@dataclass
class Chunk:
    text: str
    start: float
    end: float


@dataclass
class SceneVoice:
    audio: np.ndarray  # float32 mono, SR
    chunks: list[Chunk]
    characters: int  # billed characters

    @property
    def duration(self) -> float:
        return len(self.audio) / SR


def clean_text(narration: str) -> str:
    """Narration without the *emphasis* markers, as it should appear in subtitles."""
    return re.sub(r"\s+", " ", narration.replace("*", "")).strip()


def split_chunks(narration: str, max_words: int = 3, max_chars: int = 20) -> list[str]:
    """Split narration into short subtitle chunks, breaking at punctuation when possible."""
    words = clean_text(narration).split(" ")
    chunks: list[str] = []
    cur: list[str] = []
    for w in words:
        if cur and (len(cur) >= max_words or len(" ".join(cur + [w])) > max_chars):
            chunks.append(" ".join(cur))
            cur = []
        cur.append(w)
        if re.search(r"[.!?…:;]$|\.\.\.$", w) and len(cur) >= 2:
            chunks.append(" ".join(cur))
            cur = []
    if cur:
        chunks.append(" ".join(cur))
    return chunks


def _decode_to_array(data: bytes, suffix: str) -> np.ndarray:
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as f:
        f.write(data)
        src = f.name
    try:
        raw = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", src, "-f", "f32le", "-ac", "1", "-ar", str(SR), "-"],
            check=True, capture_output=True,
        ).stdout
    finally:
        Path(src).unlink(missing_ok=True)
    return np.frombuffer(raw, dtype=np.float32).copy()


def _ssml_for_chunks(narration: str) -> tuple[str, list[str]]:
    """Build SSML with a <mark> before every subtitle chunk.

    *word* -> <emphasis>, '...' -> pause. Marks are placed on chunk boundaries
    computed from the clean text so subtitle text and spoken text match.
    """
    chunks = split_chunks(narration)
    # Map each chunk back onto the original (with *emphasis*) word stream.
    raw_words = re.sub(r"\s+", " ", narration).strip().split(" ")
    parts: list[str] = []
    idx = 0
    for ci, chunk in enumerate(chunks):
        n = len(chunk.split(" "))
        seg = raw_words[idx: idx + n]
        idx += n
        rendered = []
        for w in seg:
            esc = html.escape(w.replace("*", ""), quote=False)
            if w.startswith("*") or w.endswith("*") or "*" in w:
                rendered.append(f'<emphasis level="strong">{esc}</emphasis>')
            else:
                rendered.append(esc)
            if w.endswith("..."):
                rendered.append('<break time="350ms"/>')
            elif re.search(r"[.!?]$", w):
                rendered.append('<break time="200ms"/>')
        parts.append(f'<mark name="c{ci}"/>' + " ".join(rendered))
    ssml = "<speak>" + " ".join(parts) + '<mark name="end"/></speak>'
    return ssml, chunks


class GoogleTTS:
    URL = "https://texttospeech.googleapis.com/v1beta1/text:synthesize"

    def __init__(self, settings: Settings):
        if not settings.tts_enabled:
            raise RuntimeError("Google voice synthesis is disabled (STUDIO_TTS_ENABLED is not true); "
                               "no request sent")
        self.s = settings
        self.auth = google_auth.resolve(settings)

    def scene(self, narration: str) -> SceneVoice:
        ssml, chunks = _ssml_for_chunks(narration)
        voice = self.s.google_tts_voice
        body = {
            "input": {"ssml": ssml},
            "voice": {"languageCode": "tr-TR", "name": voice},
            "audioConfig": {"audioEncoding": "LINEAR16", "sampleRateHertz": 24000,
                            "speakingRate": self.s.google_tts_rate, "effectsProfileId": ["headphone-class-device"]},
            "enableTimePointing": ["SSML_MARK"],
        }
        r = requests.post(self.URL, params=self.auth.params, headers=self.auth.headers, json=body, timeout=60)
        if r.status_code >= 400:
            raise RuntimeError(f"Google TTS HTTP {r.status_code}: {google_auth.mask(r.text[:300], self.s)}")
        data = r.json()
        audio = _decode_to_array(base64.b64decode(data["audioContent"]), ".wav")
        marks = {tp["markName"]: float(tp["timeSeconds"]) for tp in data.get("timepoints", [])}
        dur = len(audio) / SR
        out: list[Chunk] = []
        for i, text in enumerate(chunks):
            start = marks.get(f"c{i}", 0.0)
            end = marks.get(f"c{i + 1}", marks.get("end", dur))
            out.append(Chunk(text, start, min(end, dur)))
        # Google bills SSML characters (tags included).
        return SceneVoice(audio, out, len(ssml))


class _PerChunkTTS:
    """Synthesise each subtitle chunk separately so timing is exact."""

    gap = 0.06

    def synth(self, text: str) -> np.ndarray:  # pragma: no cover - interface
        raise NotImplementedError

    def scene(self, narration: str) -> SceneVoice:
        chunks = split_chunks(narration)
        pieces, out, t = [], [], 0.0
        gap = np.zeros(int(self.gap * SR), dtype=np.float32)
        for text in chunks:
            a = _trim_silence(self.synth(text))
            out.append(Chunk(text, t, t + len(a) / SR))
            pieces += [a, gap]
            t += (len(a) + len(gap)) / SR
        audio = np.concatenate(pieces) if pieces else np.zeros(SR, dtype=np.float32)
        return SceneVoice(audio, out, len(clean_text(narration)))


class EspeakTTS(_PerChunkTTS):
    def __init__(self, settings: Settings):
        self.bin = shutil.which("espeak-ng") or shutil.which("espeak")
        if not self.bin:
            raise RuntimeError("espeak-ng is not installed")

    def synth(self, text: str) -> np.ndarray:
        wav = subprocess.run([self.bin, "-v", "tr", "-s", "165", "-p", "45", "--stdout", text],
                             check=True, capture_output=True).stdout
        return _decode_to_array(wav, ".wav")


class GatewayTTS(_PerChunkTTS):
    def __init__(self, settings: Settings):
        if not settings.llm_base_url:
            raise RuntimeError("STUDIO_LLM_BASE_URL is not set")
        self.s = settings

    def synth(self, text: str) -> np.ndarray:
        headers = {"Authorization": f"Bearer {self.s.llm_api_key}"} if self.s.llm_api_key else {}
        r = requests.post(self.s.llm_base_url.rstrip("/") + "/audio/speech", headers=headers, timeout=120,
                          json={"model": "auto", "input": text, "voice": "alloy", "response_format": "mp3"})
        r.raise_for_status()
        return _decode_to_array(r.content, ".mp3")


def _trim_silence(a: np.ndarray, thresh: float = 0.01) -> np.ndarray:
    idx = np.where(np.abs(a) > thresh)[0]
    if len(idx) == 0:
        return a
    pad = int(0.03 * SR)
    return a[max(0, idx[0] - pad): idx[-1] + pad]


def provider(settings: Settings):
    name = settings.tts_provider
    if name == "google":
        return GoogleTTS(settings)
    if name == "gateway":
        return GatewayTTS(settings)
    if name == "espeak":
        return EspeakTTS(settings)
    raise RuntimeError(f"unknown TTS provider {name}")
