"""Narração: edge-tts (vozes neurais gratuitas, precisa de internet) ou voz do Windows."""

from __future__ import annotations

import asyncio
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from typing import Callable, Optional

from ..core import ffmpeg_path

VOICES = {
    "pt-BR-FranciscaNeural": "Francisca (feminina, Brasil)",
    "pt-BR-AntonioNeural": "Antonio (masculina, Brasil)",
    "pt-BR-ThalitaMultilingualNeural": "Thalita (feminina, Brasil)",
    "pt-PT-RaquelNeural": "Raquel (feminina, Portugal)",
    "pt-PT-DuarteNeural": "Duarte (masculina, Portugal)",
    "en-US-AndrewMultilingualNeural": "Andrew (masculina, EUA)",
    "en-US-EmmaMultilingualNeural": "Emma (feminina, EUA)",
    "es-ES-ElviraNeural": "Elvira (feminina, Espanha)",
}


@dataclass
class Word:
    text: str
    start: float  # segundos
    end: float


@dataclass
class Speech:
    path: str
    duration: float
    words: list[Word]  # vazio quando a voz não informa o tempo das palavras


_DUR_RE = re.compile(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)")


def media_duration(path: str) -> float:
    out = subprocess.run(
        [ffmpeg_path(), "-hide_banner", "-i", path],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        **_no_window(),
    ).stderr
    m = _DUR_RE.search(out)
    if not m:
        raise RuntimeError(f"Não consegui ler a duração de {path}")
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def _no_window() -> dict:
    return {"creationflags": 0x08000000} if sys.platform == "win32" else {}


async def _edge(text: str, voice: str, path: str, rate: str) -> list[Word]:
    import edge_tts

    comm = edge_tts.Communicate(text, voice, rate=rate, boundary="WordBoundary")
    words: list[Word] = []
    with open(path, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                start = chunk["offset"] / 1e7
                words.append(Word(chunk["text"], start, start + chunk["duration"] / 1e7))
    return words


def edge_tts_speak(text: str, voice: str, path: str, rate: str = "+5%") -> Speech:
    words = asyncio.run(_edge(text, voice, path, rate))
    return Speech(path, media_duration(path), words)


def windows_speak(text: str, path: str) -> Speech:
    """Voz instalada no Windows (offline). Não informa o tempo das palavras."""
    if sys.platform != "win32":
        raise RuntimeError("A voz offline só existe no Windows.")
    wav = os.path.splitext(path)[0] + ".wav"
    txt = wav + ".txt"
    with open(txt, "w", encoding="utf-8") as f:
        f.write(text)
    ps = (
        "Add-Type -AssemblyName System.Speech;"
        "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
        "$v=$s.GetInstalledVoices()|?{$_.VoiceInfo.Culture.Name -like 'pt*'}|select -First 1;"
        "if($v){$s.SelectVoice($v.VoiceInfo.Name)};"
        f"$s.SetOutputToWaveFile('{wav}');"
        f"$s.Speak([IO.File]::ReadAllText('{txt}',[Text.Encoding]::UTF8));$s.Dispose()"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], check=True, **_no_window())
    os.remove(txt)
    return Speech(wav, media_duration(wav), [])


Speaker = Callable[[str, str], Speech]  # (texto, caminho_sem_extensão) -> Speech


def make_speaker(voice: str, log: Optional[Callable[[str], None]] = None) -> Speaker:
    state = {"edge_ok": True}

    def speak(text: str, base: str) -> Speech:
        if state["edge_ok"]:
            try:
                return edge_tts_speak(text, voice, base + ".mp3")
            except Exception as exc:  # sem internet, serviço fora etc.
                state["edge_ok"] = False
                if log:
                    log(f"Narração online indisponível ({exc}); usando a voz do Windows.")
        return windows_speak(text, base)

    return speak


Caption = tuple[float, float, str, list[tuple[str, float, float]]]


def caption_chunks(text: str, speech: Speech, max_words: int = 6) -> list[Caption]:
    """Divide a fala em legendas curtas: (início, fim, texto, palavras com tempo).

    A lista de palavras fica vazia quando a voz não informa os tempos.
    """
    tokens = text.split()
    if speech.words:
        aligned = len(tokens) == len(speech.words)
        out: list[Caption] = []
        cur: list[tuple[Word, str]] = []

        def flush() -> None:
            words = [(t, w.start, w.end) for w, t in cur]
            out.append((cur[0][0].start, cur[-1][0].end, " ".join(t for _, t in cur), words))
            cur.clear()

        for i, w in enumerate(speech.words):
            cur.append((w, tokens[i] if aligned else w.text))
            last = cur[-1][1]
            end_punct = bool(re.search(r"[.!?;:,]$", last))
            if len(cur) >= max_words or (end_punct and len(cur) >= 3) or (end_punct and last[-1] in ".!?"):
                flush()
        if cur:
            flush()
        return out
    # Sem tempos: distribui pelo tamanho do texto.
    groups = [tokens[i : i + max_words] for i in range(0, len(tokens), max_words)]
    total = sum(len(" ".join(g)) for g in groups) or 1
    res: list[Caption] = []
    t = 0.0
    for g in groups:
        d = speech.duration * len(" ".join(g)) / total
        res.append((t, t + d, " ".join(g), []))
        t += d
    return res
