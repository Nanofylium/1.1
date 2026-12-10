"""Efeito 3D: separa frente e fundo pela profundidade e move a "câmera".

Objetos próximos se deslocam mais que os distantes (paralaxe), dando a
sensação de que a foto ganhou vida.
"""

from __future__ import annotations

import math
import os
import subprocess
import sys
import tempfile
from typing import Callable, Optional

import numpy as np
from PIL import Image, ImageFilter, ImageOps

from .depth import DepthFn, depth_or_default


def compose(img: Image.Image, depth: np.ndarray, w: int, h: int) -> tuple[np.ndarray, np.ndarray]:
    """Imagem inteira centralizada sobre fundo desfocado + mapa de profundidade do quadro."""
    img = ImageOps.exif_transpose(img).convert("RGB")
    bg = ImageOps.fit(img, (w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(40))
    bg = Image.eval(bg, lambda v: int(v * 0.85))
    fg = ImageOps.contain(img, (w, h), Image.LANCZOS)
    x0, y0 = (w - fg.width) // 2, (h - fg.height) // 2
    bg.paste(fg, (x0, y0))

    # Suaviza e "engorda" a frente para não rasgar nas bordas dos objetos.
    dimg = Image.fromarray((depth * 255).astype(np.uint8))
    dimg = dimg.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.GaussianBlur(3))
    dimg = dimg.resize(fg.size, Image.BILINEAR)
    dmap = np.zeros((h, w), dtype=np.float32)  # fundo desfocado = longe
    dmap[y0 : y0 + fg.height, x0 : x0 + fg.width] = np.asarray(dimg, dtype=np.float32) / 255.0
    return np.asarray(bg, dtype=np.uint8), dmap


def _ease(t: float) -> float:
    return 0.5 - 0.5 * math.cos(math.pi * t)


def render_frame(
    src: np.ndarray, dmap: np.ndarray, gx: np.ndarray, gy: np.ndarray, t: float, strength: float
) -> np.ndarray:
    import cv2

    h, w = dmap.shape
    zoom = 1.10 + 0.08 * _ease(t)  # leve aproximação, e esconde as bordas
    ang = 2 * math.pi * t
    ox = strength * math.sin(ang) * w  # a câmera faz uma elipse suave
    oy = strength * 0.45 * (1 - math.cos(ang)) * h * 0.5

    cx, cy = (w - 1) / 2, (h - 1) / 2
    bx = cx + (gx - cx) * np.float32(1 / zoom)
    by = cy + (gy - cy) * np.float32(1 / zoom)
    # Busca iterativa: acha de que ponto da foto vem cada pixel, usando a
    # profundidade do próprio ponto de origem (evita "fantasmas" nas bordas).
    sx, sy = bx, by
    for _ in range(4):
        k = cv2.remap(dmap, sx, sy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) - 0.5
        sx = bx - k * np.float32(ox)
        sy = by - k * np.float32(oy)
    return cv2.remap(src, sx, sy, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def create_parallax_video(
    image: str,
    output: str,
    size: tuple[int, int],
    duration: float,
    fps: int,
    ffmpeg: str,
    progress: Optional[Callable[[float], None]] = None,
    depth_fn: Optional[DepthFn] = None,
    strength: float = 0.05,
) -> str:
    w, h = size
    img = Image.open(image)
    img.load()
    depth = depth_or_default(depth_fn)(ImageOps.exif_transpose(img).convert("RGB"))
    src, dmap = compose(img, depth, w, h)
    gy, gx = np.mgrid[0:h, 0:w].astype(np.float32)

    frames = max(1, round(duration * fps))
    cmd = [
        ffmpeg, "-hide_banner", "-y",
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{w}x{h}", "-r", str(fps), "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        output,
    ]
    kwargs = {}
    if sys.platform == "win32":
        kwargs["creationflags"] = 0x08000000
    with tempfile.TemporaryFile() as errlog:
        proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=errlog, **kwargs)
        assert proc.stdin is not None
        try:
            for i in range(frames):
                t = i / max(1, frames - 1)
                proc.stdin.write(render_frame(src, dmap, gx, gy, t, strength).tobytes())
                if progress:
                    progress((i + 1) / frames * 0.98)
            proc.stdin.close()
        except BrokenPipeError:
            pass
        code = proc.wait()
        if code != 0:
            errlog.seek(0)
            tail = errlog.read().decode("utf-8", "replace").strip().splitlines()[-15:]
            raise RuntimeError("O ffmpeg falhou:\n" + "\n".join(tail))
    if progress:
        progress(1.0)
    return output
