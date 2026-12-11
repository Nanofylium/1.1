"""Uso pela linha de comando: VideoCreator.exe foto.jpg [opções]"""

from __future__ import annotations

import argparse
import sys

from . import __version__
from .core import EFFECTS, RESOLUTIONS, VideoOptions, create_video


def parse_args(argv: list[str]) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="VideoCreator",
        description="Transforma uma imagem em um vídeo MP4 (padrão: 15 segundos). "
        'Para criar um vídeo a partir de um tema: VideoCreator tema "seu pedido".',
    )
    p.add_argument("imagem", help="arquivo de imagem (jpg, png, webp...)")
    p.add_argument("-o", "--saida", help="arquivo MP4 de saída (padrão: <imagem>_video.mp4)")
    p.add_argument("-d", "--duracao", type=float, default=15.0, help="duração em segundos (padrão: 15)")
    p.add_argument("-r", "--resolucao", choices=list(RESOLUTIONS), default="horizontal")
    p.add_argument("-e", "--efeito", choices=list(EFFECTS), default="3d")
    p.add_argument("--fps", type=int, default=30)
    p.add_argument("-m", "--musica", default="", help="música de fundo (mp3, wav, m4a...)")
    p.add_argument("--inicio-musica", default="0",
                   help='segundo da música onde começar (ex.: 45), ou "refrao" para achar o refrão sozinho')
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return p.parse_args(argv)


def story_main(argv: list[str]) -> int:
    from . import settings
    from .story.pipeline import StoryOptions, make_video

    p = argparse.ArgumentParser(
        prog="VideoCreator tema",
        description="Cria um vídeo completo a partir de um tema (roteiro, narração, imagens, legendas).",
    )
    p.add_argument("pedido", nargs="?", help='tema do vídeo, ex.: "curiosidades sobre o oceano"')
    p.add_argument("--texto", help="arquivo .txt com a narração pronta (um parágrafo por cena, sem IA)")
    p.add_argument("-o", "--saida", help="arquivo MP4 de saída (padrão: pasta Vídeos)")
    p.add_argument("-d", "--duracao", type=int, default=60, help="duração aproximada em segundos (padrão: 60)")
    p.add_argument("-r", "--resolucao", choices=list(RESOLUTIONS), default="horizontal")
    p.add_argument("--pasta", default="", help="pasta com suas fotos/vídeos para usar nas cenas")
    p.add_argument("--musica", default="", help="música de fundo (mp3, wav...)")
    p.add_argument("--voz", help="voz da narração, ex.: pt-BR-AntonioNeural")
    p.add_argument("--ia", choices=["claude", "openai", "manual"], help="quem escreve o roteiro")
    p.add_argument("--sem-legenda", action="store_true")
    args = p.parse_args(argv)

    cfg = settings.load()
    if args.voz:
        cfg["voice"] = args.voz
    if args.ia:
        cfg["llm_provider"] = args.ia
    topic = args.pedido or ""
    if args.texto:
        with open(args.texto, encoding="utf-8") as f:
            topic = f.read()
        cfg["llm_provider"] = "manual"
    if not topic.strip():
        p.error("informe o pedido ou --texto")
    opts = StoryOptions(seconds=args.duracao, resolution=args.resolucao, media_folder=args.pasta,
                        music=args.musica, captions=not args.sem_legenda)
    try:
        make_video(topic, cfg, opts, args.saida, log=print)
    except Exception as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1
    return 0


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "tema":
        return story_main(argv[1:])
    args = parse_args(argv)
    opts = VideoOptions(
        duration=args.duracao, resolution=args.resolucao, effect=args.efeito, fps=args.fps,
        music=args.musica,
    )
    if str(args.inicio_musica).lower() in ("refrao", "refrão", "chorus", "auto"):
        opts.music_chorus = True
    else:
        try:
            opts.music_start = float(args.inicio_musica)
        except ValueError:
            print('Erro: --inicio-musica precisa ser um número ou "refrao".', file=sys.stderr)
            return 2

    def show(frac: float) -> None:
        print(f"\rGerando vídeo... {frac * 100:5.1f}%", end="", flush=True)

    try:
        out = create_video(args.imagem, args.saida, opts, progress=show)
    except Exception as exc:
        print(f"\nErro: {exc}", file=sys.stderr)
        return 1
    print(f"\nPronto: {out}")
    return 0
