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
    music: str = ""  # música de fundo (opcional)
    music_start: float = 0.0  # a partir de qual segundo da música
    music_chorus: bool = False  # acha o refrão sozinho e começa nele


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
    """Cria o vídeo (com música de fundo, se houver) e devolve o caminho do MP4.

    `progress` recebe valores de 0.0 a 1.0 durante a codificação.
    """
    opts = opts or VideoOptions()
    if not opts.music:
        return _render(image, output, opts, progress, depth_fn)
    if not os.path.isfile(opts.music):
        raise FileNotFoundError(f"Música não encontrada: {opts.music}")
    output = output or default_output(image)
    base, ext = os.path.splitext(output)
    silent = base + ".sem_audio" + ext
    try:
        start = opts.music_start
        if opts.music_chorus:
            from .chorus import find_chorus

            start = find_chorus(opts.music, opts.duration)
        _render(image, silent, opts, progress, depth_fn)
        add_music(silent, opts.music, output, opts.duration, start)
    finally:
        if os.path.exists(silent):
            os.remove(silent)
    return output


def add_music(video: str, music: str, output: str, duration: float, start: float = 0.0) -> str:
    """Coloca a música no vídeo, com entrada e saída suaves."""
    fade = min(1.5, duration / 4)
    cmd = [
        ffmpeg_path(), "-hide_banner", "-y", "-i", video,
        "-ss", f"{max(0.0, start)}", "-stream_loop", "-1", "-i", music,
        "-filter_complex",
        f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,"
        f"afade=t=in:st=0:d=0.5,afade=t=out:st={duration - fade:.3f}:d={fade:.3f}[a]",
        "-map", "0:v", "-map", "[a]", "-t", f"{duration}",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", output,
    ]
    kwargs = {"creationflags": 0x08000000} if sys.platform == "win32" else {}
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kwargs)
    if p.returncode != 0:
        raise RuntimeError("O ffmpeg falhou ao colocar a música:\n" + "\n".join(p.stderr.splitlines()[-10:]))
    return output


def _render(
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
