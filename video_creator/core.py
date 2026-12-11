"""Geração do vídeo a partir de uma imagem usando ffmpeg."""

from __future__ import annotations

import os
import re
import subprocess
import sys
from dataclasses import dataclass
from typing import Callable, Optional

RESOLUTIONS = {
    "horizontal": (1920, 1080),  # YouTube, TV
    "vertical": (1080, 1920),    # Reels, TikTok, Shorts, Status
    "quadrado": (1080, 1080),    # Feed do Instagram
}

EFFECTS = ("3d", "zoom-in", "zoom-out", "pan", "nenhum")

IMAGE_EXTENSIONS = (".jpg", ".jpeg", ".png", ".bmp", ".webp", ".gif", ".tif", ".tiff")


@dataclass
class VideoOptions:
    duration: float = 15.0
    resolution: str = "horizontal"
    effect: str = "3d"
    fps: int = 30
    zoom: float = 1.2  # zoom máximo (1.2 = 20%)


def ffmpeg_path() -> str:
    """Caminho do ffmpeg: o embutido no .exe, o do imageio-ffmpeg ou o do sistema."""
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # pragma: no cover - fallback
        return "ffmpeg"


def build_filter(opts: VideoOptions) -> str:
    """Monta o filtro: fundo desfocado + imagem inteira no centro + movimento."""
    if opts.resolution not in RESOLUTIONS:
        raise ValueError(f"Resolução inválida: {opts.resolution}")
    if opts.effect not in EFFECTS or opts.effect == "3d":
        raise ValueError(f"Efeito inválido: {opts.effect}")

    w, h = RESOLUTIONS[opts.resolution]
    frames = max(1, round(opts.duration * opts.fps))
    z = opts.zoom
    # Trabalha em resolução 4x maior para o movimento ficar suave (sem tremer).
    up = 4
    W, H = w * up, h * up

    compose = (
        f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
        f"boxblur=luma_radius=40:luma_power=2,eq=brightness=-0.08[bg];"
        f"[0:v]scale={w}:{h}:force_original_aspect_ratio=decrease[fg];"
        f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1,scale={W}:{H}:flags=bicubic"
    )

    last = max(1, frames - 1)
    if opts.effect == "zoom-in":
        zexpr = f"1+({z}-1)*on/{last}"
        xexpr, yexpr = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif opts.effect == "zoom-out":
        zexpr = f"{z}-({z}-1)*on/{last}"
        xexpr, yexpr = "iw/2-(iw/zoom/2)", "ih/2-(ih/zoom/2)"
    elif opts.effect == "pan":
        zexpr = f"{z}"
        xexpr, yexpr = f"(iw-iw/zoom)*on/{last}", "ih/2-(ih/zoom/2)"
    else:
        zexpr = "1"
        xexpr, yexpr = "0", "0"

    move = (
        f"zoompan=z='{zexpr}':x='{xexpr}':y='{yexpr}':d={frames}:s={w}x{h}:fps={opts.fps},"
        f"scale=out_range=tv,format=yuv420p[v]"
    )
    return f"{compose},{move}"


def build_command(image: str, output: str, opts: VideoOptions) -> list[str]:
    return [
        ffmpeg_path(),
        "-hide_banner",
        "-y",
        "-i", image,
        "-filter_complex", build_filter(opts),
        "-map", "[v]",
        "-t", f"{opts.duration}",
        "-r", str(opts.fps),
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "18",
        "-pix_fmt", "yuv420p",
        "-movflags", "+faststart",
        output,
    ]


def default_output(image: str) -> str:
    base, _ = os.path.splitext(image)
    return base + "_video.mp4"


_TIME_RE = re.compile(r"time=(\d+):(\d+):(\d+(?:\.\d+)?)")


def create_video(
    image: str,
    output: Optional[str] = None,
    opts: Optional[VideoOptions] = None,
    progress: Optional[Callable[[float], None]] = None,
    depth_fn=None,
) -> str:
    """Cria o vídeo e devolve o caminho do arquivo MP4.

    `progress` recebe valores de 0.0 a 1.0 durante a codificação.
    """
    opts = opts or VideoOptions()
    if not os.path.isfile(image):
        raise FileNotFoundError(f"Imagem não encontrada: {image}")
    if opts.duration <= 0:
        raise ValueError("A duração precisa ser maior que zero.")
    if opts.resolution not in RESOLUTIONS or opts.effect not in EFFECTS:
        raise ValueError("Formato ou efeito inválido.")
    output = output or default_output(image)

    if opts.effect == "3d":
        from .parallax import create_parallax_video

        return create_parallax_video(
            image, output, RESOLUTIONS[opts.resolution], opts.duration, opts.fps,
            ffmpeg_path(), progress=progress, depth_fn=depth_fn,
        )

    cmd = build_command(image, output, opts)
    kwargs = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = 0x08000000  # CREATE_NO_WINDOW: sem janela preta

    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
        universal_newlines=True,
        encoding="utf-8",
        errors="replace",
        **kwargs,
    )
    tail: list[str] = []
    assert proc.stderr is not None
    buf = ""
    while True:
        ch = proc.stderr.read(1)
        if not ch:
            break
        if ch in "\r\n":
            line = buf.strip()
            buf = ""
            if not line:
                continue
            tail = (tail + [line])[-20:]
            m = _TIME_RE.search(line)
            if m and progress:
                secs = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
                progress(min(1.0, secs / opts.duration))
        else:
            buf += ch
    code = proc.wait()
    if code != 0:
        raise RuntimeError("O ffmpeg falhou:\n" + "\n".join(tail))
    if progress:
        progress(1.0)
    return output
