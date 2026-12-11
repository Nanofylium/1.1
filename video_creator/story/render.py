"""Montagem: cada cena vira um clipe (imagem/vídeo + legenda + narração) e depois tudo é unido."""

from __future__ import annotations

import os
import subprocess
import sys
import textwrap
from typing import Optional

from PIL import Image, ImageDraw, ImageFilter, ImageFont

from ..core import ffmpeg_path

_FONTS = [
    r"C:\Windows\Fonts\segoeuib.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
]

PALETTES = [
    ((20, 30, 70), (90, 40, 140)),
    ((10, 60, 80), (20, 140, 130)),
    ((70, 20, 40), (190, 80, 60)),
    ((25, 25, 35), (70, 80, 110)),
]


def font(size: int) -> ImageFont.FreeTypeFont:
    for f in _FONTS:
        if os.path.isfile(f):
            return ImageFont.truetype(f, size)
    return ImageFont.load_default(size=size)


def run(cmd: list[str]) -> None:
    kw = {"creationflags": 0x08000000} if sys.platform == "win32" else {}
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", **kw)
    if p.returncode != 0:
        tail = "\n".join(p.stderr.strip().splitlines()[-12:])
        raise RuntimeError("O ffmpeg falhou:\n" + tail)


def _wrap(draw: ImageDraw.ImageDraw, text: str, fnt, max_w: int) -> list[str]:
    words, lines, cur = text.split(), [], ""
    for w in words:
        test = (cur + " " + w).strip()
        if draw.textlength(test, font=fnt) <= max_w or not cur:
            cur = test
        else:
            lines.append(cur)
            cur = w
    if cur:
        lines.append(cur)
    return lines


HIGHLIGHT = (255, 214, 0, 255)


def caption_png(text: str, size: tuple[int, int], path: str, title: bool = False,
                highlight: int = -1) -> tuple[str, int, int]:
    """Legenda (ou título) em PNG transparente, recortado. Devolve (arquivo, x, y).

    `highlight` é o índice da palavra em destaque (amarela), ou -1 para nenhuma.
    """
    w, h = size
    base = min(w, h)
    fnt = font(int(base * (0.085 if title else 0.056)))
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    lines = _wrap(d, text, fnt, int(w * (0.8 if title else 0.86)))
    asc, desc = fnt.getmetrics()
    lh = int((asc + desc) * 1.12)
    block_h = lh * len(lines)
    y = (h - block_h) // 2 if title else int(h * (0.80 if h > w else 0.84)) - block_h // 2
    stroke = max(2, base // 160)
    if title:
        band = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(band).rectangle([0, y - lh, w, y + block_h + lh], fill=(0, 0, 0, 120))
        img = Image.alpha_composite(img, band.filter(ImageFilter.GaussianBlur(lh // 2)))
        d = ImageDraw.Draw(img)
    space = d.textlength(" ", font=fnt)
    k = 0
    for line in lines:
        words = line.split(" ")
        x = (w - d.textlength(line, font=fnt)) / 2
        for word in words:
            color = HIGHLIGHT if k == highlight else (255, 255, 255, 255)
            d.text((x, y), word, font=fnt, fill=color, stroke_width=stroke, stroke_fill=(0, 0, 0, 230))
            x += d.textlength(word, font=fnt) + space
            k += 1
        y += lh
    box = img.getbbox() or (0, 0, 2, 2)
    img.crop(box).save(path)
    return path, box[0], box[1]


def title_card(text: str, size: tuple[int, int], path: str, index: int = 0) -> str:
    """Fundo em degradê quando não há imagem/vídeo para a cena."""
    w, h = size
    c1, c2 = PALETTES[index % len(PALETTES)]
    grad = Image.linear_gradient("L").resize((w, h)).rotate(30, expand=False)
    img = Image.composite(Image.new("RGB", (w, h), c2), Image.new("RGB", (w, h), c1), grad)
    d = ImageDraw.Draw(img)
    for i in range(6):  # círculos de luz desfocados
        r = int(min(w, h) * (0.15 + 0.05 * ((index + i) % 4)))
        cx = int(w * ((i * 0.37 + index * 0.21) % 1))
        cy = int(h * ((i * 0.61 + index * 0.13) % 1))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=tuple(min(255, v + 40) for v in c2))
    img = img.filter(ImageFilter.GaussianBlur(min(w, h) // 12))
    img.save(path)
    return path


def scene_clip(
    visual: str,
    visual_is_video: bool,
    audio: str,
    duration: float,
    captions: list,
    size: tuple[int, int],
    fps: int,
    workdir: str,
    index: int,
    title: Optional[str] = None,
) -> str:
    w, h = size
    out = os.path.join(workdir, f"cena_{index:02d}.mp4")
    cmd = [ffmpeg_path(), "-hide_banner", "-y"]
    if visual_is_video:
        cmd += ["-stream_loop", "-1", "-i", visual]
    else:
        cmd += ["-loop", "1", "-i", visual]
    cmd += ["-i", audio]

    overlays = []  # (png, x, y, início, fim)
    for j, cap in enumerate(captions):
        a, b, text = cap[0], cap[1], cap[2]
        words = cap[3] if len(cap) > 3 else []
        if words and len(words) == len(text.split()):
            # karaokê: uma imagem por palavra, com a palavra falada em amarelo
            for k, (_, ws, _) in enumerate(words):
                we = words[k + 1][1] if k + 1 < len(words) else b
                ws = a if k == 0 else ws
                png, x, y = caption_png(text, size, os.path.join(workdir, f"leg_{index:02d}_{j:02d}_{k:02d}.png"),
                                        highlight=k)
                overlays.append((png, x, y, ws, we))
        else:
            png, x, y = caption_png(text, size, os.path.join(workdir, f"leg_{index:02d}_{j:02d}.png"))
            overlays.append((png, x, y, a, b))
    if title:
        png, x, y = caption_png(title, size, os.path.join(workdir, f"titulo_{index:02d}.png"), title=True)
        overlays.append((png, x, y, 0.0, min(3.0, duration)))
    for o in overlays:
        cmd += ["-i", o[0]]

    fade = min(0.35, duration / 4)
    chain = [
        f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},"
        f"fps={fps},setsar=1,format=yuv420p[v0]"
    ]
    last = "v0"
    for k, (_, x, y, a, b) in enumerate(overlays):
        chain.append(f"[{last}][{k + 2}:v]overlay={x}:{y}:enable='between(t,{a:.3f},{b - 0.001:.3f})'[v{k + 1}]")
        last = f"v{k + 1}"
    chain.append(
        f"[{last}]fade=t=in:st=0:d={fade:.2f},fade=t=out:st={duration - fade:.3f}:d={fade:.2f},"
        f"format=yuv420p[vout]"
    )
    chain.append(f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,apad[aout]")
    cmd += [
        "-filter_complex", ";".join(chain),
        "-map", "[vout]", "-map", "[aout]",
        "-t", f"{duration:.3f}",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-r", str(fps),
        "-c:a", "aac", "-b:a", "160k", "-ar", "48000",
        out,
    ]
    run(cmd)
    return out


def concat(clips: list[str], output: str, workdir: str, music: Optional[str] = None,
           total: Optional[float] = None) -> str:
    lst = os.path.join(workdir, "lista.txt")
    with open(lst, "w", encoding="utf-8") as f:
        for c in clips:
            f.write("file '" + c.replace("\\", "/").replace("'", "'\\''") + "'\n")
    if not music:
        run([ffmpeg_path(), "-hide_banner", "-y", "-f", "concat", "-safe", "0", "-i", lst,
             "-c", "copy", "-movflags", "+faststart", output])
        return output
    joined = os.path.join(workdir, "junto.mp4")
    run([ffmpeg_path(), "-hide_banner", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", joined])
    total = total or 0
    fade_st = max(0.0, total - 2.0)
    run([
        ffmpeg_path(), "-hide_banner", "-y", "-i", joined, "-stream_loop", "-1", "-i", music,
        "-filter_complex",
        f"[1:a]aformat=sample_rates=48000:channel_layouts=stereo,volume=0.12,"
        f"afade=t=out:st={fade_st:.2f}:d=2[m];[0:a][m]amix=inputs=2:duration=first:normalize=0[a]",
        "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart", output,
    ])
    return output
