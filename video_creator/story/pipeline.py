"""Orquestra o Modo Tema: pedido -> roteiro -> mídia -> narração -> vídeo final."""

from __future__ import annotations

import os
import shutil
import tempfile
from dataclasses import dataclass, field
from typing import Callable, Optional

from ..core import RESOLUTIONS, VideoOptions, create_video
from . import media, render
from .script import Script, write_script
from .tts import Speaker, caption_chunks, make_speaker

Log = Callable[[str], None]
Progress = Callable[[float], None]


@dataclass
class StoryOptions:
    seconds: int = 60  # duração aproximada desejada
    resolution: str = "horizontal"
    fps: int = 30
    image_effect: str = "3d"  # efeito nas fotos (3d, zoom-in...)
    media_folder: str = ""  # fotos/vídeos próprios (usados em ordem)
    music: str = ""  # arquivo de música de fundo (opcional)
    captions: bool = True
    keep_workdir: bool = False
    extra: dict = field(default_factory=dict)


def slug(text: str) -> str:
    keep = "".join(c if c.isalnum() or c in " -_" else " " for c in text)
    return "_".join(keep.split())[:50] or "video"


def make_video(
    topic: str,
    cfg: dict,
    opts: StoryOptions,
    output: Optional[str] = None,
    log: Log = print,
    progress: Optional[Progress] = None,
    script: Optional[Script] = None,
    speaker: Optional[Speaker] = None,
) -> str:
    if opts.resolution not in RESOLUTIONS:
        raise ValueError("Formato inválido.")
    size = RESOLUTIONS[opts.resolution]
    prog = progress or (lambda f: None)

    if script is None:
        log("Escrevendo o roteiro...")
        script = write_script(topic, opts.seconds, cfg)
    log(f"Roteiro: \"{script.title}\" com {len(script.scenes)} cenas.")
    prog(0.08)

    output = output or os.path.join(os.path.expanduser("~"), "Videos", slug(script.title) + ".mp4")
    os.makedirs(os.path.dirname(os.path.abspath(output)), exist_ok=True)

    work = tempfile.mkdtemp(prefix="videocreator_")
    speak = speaker or make_speaker(cfg.get("voice", "pt-BR-FranciscaNeural"), log)
    own = media.local_media(opts.media_folder)
    stock = None
    if cfg.get("pexels_api_key") and not own:
        cache = os.path.join(tempfile.gettempdir(), "videocreator_pexels")
        stock = media.Pexels(cfg["pexels_api_key"], cache, size)
    if not own and not stock:
        log("Sem chave do Pexels nem pasta de mídia: usando fundos animados.")

    try:
        clips, total = [], 0.0
        n = len(script.scenes)
        for i, scene in enumerate(script.scenes):
            base = i / n
            log(f"Cena {i + 1}/{n}: narração...")
            sp = speak(scene.narration, os.path.join(work, f"voz_{i:02d}"))
            dur = sp.duration + (0.6 if i == n - 1 else 0.3)

            visual, is_video = None, False
            if own:
                visual = own[i % len(own)]
                is_video = media.is_video(visual)
            elif stock:
                kws, locale = scene.keywords, ""
                if not kws:  # texto próprio sem [palavras-chave]: busca em português
                    kws, locale = media.guess_keywords(scene.narration), "pt-BR"
                log(f"Cena {i + 1}/{n}: buscando vídeo ({', '.join(kws) or '-'})...")
                visual = stock.find(kws, dur, locale)
                is_video = visual is not None
                if visual is None:
                    visual = stock.find_photo(kws, locale)
                    if visual:
                        log(f"Cena {i + 1}/{n}: sem vídeo, usando foto com efeito {opts.image_effect}.")
            if visual is None:
                visual = render.title_card(scene.narration, size, os.path.join(work, f"fundo_{i:02d}.png"), i)
            if not is_video:
                log(f"Cena {i + 1}/{n}: animando imagem...")
                effect = opts.image_effect if visual.startswith(work) is False else "zoom-in"
                anim = os.path.join(work, f"anim_{i:02d}.mp4")
                try:
                    create_video(visual, anim, VideoOptions(duration=dur, resolution=opts.resolution,
                                                            effect=effect, fps=opts.fps))
                except Exception as exc:
                    if effect == "zoom-in":
                        raise
                    log(f"Efeito {effect} falhou ({exc}); usando zoom.")
                    create_video(visual, anim, VideoOptions(duration=dur, resolution=opts.resolution,
                                                            effect="zoom-in", fps=opts.fps))
                visual, is_video = anim, True

            caps = caption_chunks(scene.narration, sp) if opts.captions else []
            log(f"Cena {i + 1}/{n}: montando...")
            clips.append(render.scene_clip(
                visual, is_video, sp.path, dur, caps, size, opts.fps, work, i,
                title=script.title if i == 0 else None,
            ))
            total += dur
            prog(0.08 + 0.85 * (base + 1 / n))

        log("Juntando as cenas...")
        render.concat(clips, output, work, music=opts.music or None, total=total)
        prog(1.0)
        log(f"Pronto: {output}")
        return output
    finally:
        if not opts.keep_workdir:
            shutil.rmtree(work, ignore_errors=True)
