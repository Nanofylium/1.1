"""Acha o refrão de uma música: o trecho que mais se repete e tem mais energia.

Mesma ideia do pychorus: compara o "cromagrama" (notas tocadas ao longo do tempo)
consigo mesmo para achar partes repetidas e escolhe a repetição mais forte.
"""

from __future__ import annotations

import subprocess
import sys

import numpy as np

from .core import ffmpeg_path

SR = 11025
HOP = 0.25  # segundos entre quadros de análise


def load_audio(path: str, sr: int = SR) -> np.ndarray:
    kw = {"creationflags": 0x08000000} if sys.platform == "win32" else {}
    raw = subprocess.run(
        [ffmpeg_path(), "-v", "error", "-i", path, "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
        capture_output=True, check=True, **kw,
    ).stdout
    return np.frombuffer(raw, dtype=np.float32)


def features(y: np.ndarray, sr: int = SR) -> tuple[np.ndarray, np.ndarray]:
    """Cromagrama (quadros x 12) e energia (quadros)."""
    n = 4096
    hop = int(HOP * sr)
    frames = max(1, 1 + (len(y) - n) // hop)
    win = np.hanning(n).astype(np.float32)
    freqs = np.fft.rfftfreq(n, 1 / sr)
    valid = (freqs > 55) & (freqs < 2000)
    pitch = np.round(12 * np.log2(freqs[valid] / 440.0)).astype(int) % 12
    chroma = np.zeros((frames, 12), dtype=np.float32)
    rms = np.zeros(frames, dtype=np.float32)
    for i in range(frames):
        seg = y[i * hop : i * hop + n]
        if len(seg) < n:
            seg = np.pad(seg, (0, n - len(seg)))
        mag = np.abs(np.fft.rfft(seg * win))[valid]
        chroma[i] = np.bincount(pitch, weights=mag, minlength=12)
        rms[i] = np.sqrt(np.mean(seg ** 2))
    # suaviza 1 s para ignorar notas soltas
    k = max(1, int(1 / HOP))
    kernel = np.ones(k) / k
    chroma = np.apply_along_axis(lambda c: np.convolve(c, kernel, mode="same"), 0, chroma)
    chroma /= np.linalg.norm(chroma, axis=1, keepdims=True) + 1e-9
    # tira o "tom médio" da música para destacar o que muda entre as partes
    chroma -= chroma.mean(axis=0, keepdims=True)
    chroma /= np.linalg.norm(chroma, axis=1, keepdims=True) + 1e-9
    return chroma, rms


def find_chorus(path: str, length: float = 15.0) -> float:
    """Segundo em que o refrão começa (ou o trecho mais forte, se não achar repetição)."""
    y = load_audio(path)
    duration = len(y) / SR
    if duration <= length + 1:
        return 0.0
    chroma, rms = features(y)
    nf = len(rms)
    win = int(length / HOP)
    min_lag = int(10 / HOP)  # repetições a pelo menos 10 s de distância

    def window_mean(x: np.ndarray) -> np.ndarray:
        c = np.concatenate([[0], np.cumsum(x)])
        return (c[win:] - c[:-win]) / win

    sim = chroma @ chroma.T  # semelhança entre todos os momentos
    # rep_w[i] = o quanto o trecho que começa em i se repete inteiro em outro ponto
    n_w = nf - win + 1
    rep_w = np.zeros(n_w, dtype=np.float32)
    for lag in range(min_lag, nf - win + 1):
        m = window_mean(np.diagonal(sim, offset=lag))  # trecho i parecido com trecho i+lag
        rep_w[: len(m)] = np.maximum(rep_w[: len(m)], m)
        rep_w[lag : lag + len(m)] = np.maximum(rep_w[lag : lag + len(m)], m)
    en_w = window_mean(rms)
    norm = lambda x: (x - x.min()) / (x.max() - x.min() + 1e-9)  # noqa: E731
    score = 0.55 * norm(rep_w) + 0.45 * norm(en_w)
    # evita a introdução e o final
    starts = np.arange(len(score)) * HOP
    score[(starts < duration * 0.12) | (starts > duration * 0.85 - length)] = -1
    best = int(np.argmax(score)) * HOP
    # começa um pouco antes, no ponto mais quieto do segundo anterior (início da frase)
    i0 = max(0, int((best - 1.0) / HOP))
    i1 = max(i0 + 1, int(best / HOP) + 1)
    quiet = i0 + int(np.argmin(rms[i0:i1]))
    return round(quiet * HOP, 2)
