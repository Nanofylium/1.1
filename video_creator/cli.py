"""Uso pela linha de comando: VideoCreator.exe foto.jpg [opções]"""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .core import EFFECTS, RESOLUTIONS, VideoOptions, create_video


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="VideoCreator",
        description="Transforma uma imagem em um vídeo MP4 (padrão: 15 segundos).",
    )
    p.add_argument("imagem", help="arquivo de imagem (jpg, png, webp...)")
    p.add_argument("-o", "--saida", help="arquivo MP4 de saída (padrão: <imagem>_video.mp4)")
    p.add_argument("-d", "--duracao", type=float, default=15.0, help="duração em segundos (padrão: 15)")
    p.add_argument("-r", "--resolucao", choices=list(RESOLUTIONS), default="horizontal")
    p.add_argument("-e", "--efeito", choices=list(EFFECTS), default="zoom-in")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    opts = VideoOptions(
        duration=args.duracao, resolution=args.resolucao, effect=args.efeito, fps=args.fps
    )

    def show(frac: float) -> None:
        print(f"\rGerando vídeo... {frac * 100:5.1f}%", end="", flush=True)

    try:
        out = create_video(args.imagem, args.saida, opts, progress=show)
    except Exception as exc:
        print(f"\nErro: {exc}", file=sys.stderr)
        return 1
    print(f"\nPronto: {out}")
    return 0
