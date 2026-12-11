"""Janela (Tkinter) com três abas: Tema (estilo Manus), Foto → vídeo e Configurações."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

from . import __version__, settings
from .core import EFFECTS, IMAGE_EXTENSIONS, RESOLUTIONS, VideoOptions, create_video, default_output

PAD = {"padx": 8, "pady": 4}
TITLE = "Video Creator"


def open_folder(path: str) -> None:
    if sys.platform == "win32":
        os.startfile(path)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def finished(root: tk.Misc, out: str) -> None:
    if messagebox.askyesno(TITLE, "Vídeo criado! Abrir a pasta?", parent=root):
        open_folder(os.path.dirname(os.path.abspath(out)))


class StoryTab(ttk.Frame):
    """Escreva um pedido e o programa faz roteiro, narração, imagens, legendas e montagem."""

    def __init__(self, master, app: "App") -> None:
        super().__init__(master, padding=12)
        self.app = app
        self.seconds = tk.IntVar(value=60)
        self.resolution = tk.StringVar(value="horizontal")
        self.folder = tk.StringVar()
        self.music = tk.StringVar()
        self.output = tk.StringVar()
        self.manual = tk.BooleanVar(value=False)

        ttk.Label(self, text="Sobre o que é o vídeo? (ou o texto da narração, se marcar a opção abaixo)").grid(
            row=0, column=0, columnspan=3, sticky="w", **PAD)
        self.topic = scrolledtext.ScrolledText(self, width=70, height=9, wrap="word")
        self.topic.grid(row=1, column=0, columnspan=3, **PAD)
        self.topic.insert("1.0", "Explique em 1 minuto como funciona a energia solar, para leigos.")
        ttk.Checkbutton(self, text="Usar meu texto como narração (cada parágrafo é uma cena, sem IA)",
                        variable=self.manual).grid(row=2, column=0, columnspan=3, sticky="w", **PAD)

        row = 3
        ttk.Label(self, text="Duração (s):").grid(row=row, column=0, sticky="w", **PAD)
        ttk.Combobox(self, textvariable=self.seconds, values=[30, 45, 60, 90, 120, 180],
                     width=8).grid(row=row, column=1, sticky="w", **PAD)
        row += 1
        ttk.Label(self, text="Formato:").grid(row=row, column=0, sticky="w", **PAD)
        ttk.Combobox(self, textvariable=self.resolution, values=list(RESOLUTIONS), state="readonly",
                     width=14).grid(row=row, column=1, sticky="w", **PAD)
        row += 1
        ttk.Label(self, text="Minhas fotos/vídeos (opcional):").grid(row=row, column=0, sticky="w", **PAD)
        ttk.Entry(self, textvariable=self.folder, width=46).grid(row=row, column=1, sticky="w", **PAD)
        ttk.Button(self, text="Pasta...", command=self.pick_folder).grid(row=row, column=2, **PAD)
        row += 1
        ttk.Label(self, text="Música de fundo (opcional):").grid(row=row, column=0, sticky="w", **PAD)
        ttk.Entry(self, textvariable=self.music, width=46).grid(row=row, column=1, sticky="w", **PAD)
        ttk.Button(self, text="Arquivo...", command=self.pick_music).grid(row=row, column=2, **PAD)
        row += 1
        ttk.Label(self, text="Salvar como (opcional):").grid(row=row, column=0, sticky="w", **PAD)
        ttk.Entry(self, textvariable=self.output, width=46).grid(row=row, column=1, sticky="w", **PAD)
        ttk.Button(self, text="Alterar...", command=self.pick_output).grid(row=row, column=2, **PAD)
        row += 1
        self.bar = ttk.Progressbar(self, length=560, maximum=1.0)
        self.bar.grid(row=row, column=0, columnspan=3, **PAD)
        row += 1
        self.log = scrolledtext.ScrolledText(self, width=70, height=7, state="disabled", wrap="word")
        self.log.grid(row=row, column=0, columnspan=3, **PAD)
        row += 1
        buttons = ttk.Frame(self)
        buttons.grid(row=row, column=0, columnspan=3, pady=8)
        self.preview = ttk.Button(buttons, text="Ver roteiro antes (editável)", command=self.make_preview)
        self.preview.pack(side="left", padx=6)
        self.go = ttk.Button(buttons, text="Criar vídeo", command=self.start)
        self.go.pack(side="left", padx=6)

    def make_preview(self) -> None:
        topic = self.topic.get("1.0", "end").strip()
        if not topic:
            messagebox.showwarning(TITLE, "Escreva o tema do vídeo.")
            return
        cfg = self.app.config_values()
        try:
            seconds = int(self.seconds.get())
        except (tk.TclError, ValueError):
            seconds = 60
        self.preview.state(["disabled"])
        self.write("Escrevendo o roteiro...")
        threading.Thread(target=self._preview_run, args=(topic, seconds, cfg), daemon=True).start()

    def _preview_run(self, topic: str, seconds: int, cfg: dict) -> None:
        from .story.script import to_text, write_script

        try:
            text = to_text(write_script(topic, seconds, cfg))
        except Exception as exc:
            self.after(0, self._preview_done, None, str(exc))
        else:
            self.after(0, self._preview_done, text, None)

    def _preview_done(self, text, err) -> None:
        self.preview.state(["!disabled"])
        if err:
            self.write("Erro: " + err)
            messagebox.showerror(TITLE, err)
            return
        self.topic.delete("1.0", "end")
        self.topic.insert("1.0", text)
        self.manual.set(True)
        self.write("Roteiro pronto. Edite o texto se quiser (cada parágrafo é uma cena; "
                   "[palavras] no fim escolhem o vídeo) e clique em Criar vídeo.")

    def pick_folder(self) -> None:
        d = filedialog.askdirectory(title="Pasta com fotos e vídeos")
        if d:
            self.folder.set(d)

    def pick_music(self) -> None:
        f = filedialog.askopenfilename(title="Música", filetypes=[("Áudio", "*.mp3 *.wav *.m4a *.ogg *.aac"), ("Todos", "*.*")])
        if f:
            self.music.set(f)

    def pick_output(self) -> None:
        f = filedialog.asksaveasfilename(title="Salvar vídeo", defaultextension=".mp4", filetypes=[("Vídeo MP4", "*.mp4")])
        if f:
            self.output.set(f)

    def write(self, msg: str) -> None:
        self.log.configure(state="normal")
        self.log.insert("end", msg + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def start(self) -> None:
        from .story.pipeline import StoryOptions

        topic = self.topic.get("1.0", "end").strip()
        if not topic:
            messagebox.showwarning(TITLE, "Escreva o tema do vídeo.")
            return
        cfg = self.app.config_values()
        if self.manual.get():
            cfg["llm_provider"] = "manual"
        try:
            opts = StoryOptions(seconds=int(self.seconds.get()), resolution=self.resolution.get(),
                                media_folder=self.folder.get().strip(), music=self.music.get().strip())
        except (tk.TclError, ValueError):
            messagebox.showwarning(TITLE, "Duração inválida.")
            return
        self.go.state(["disabled"])
        self.bar.configure(value=0)
        threading.Thread(target=self.run, args=(topic, cfg, opts, self.output.get().strip() or None),
                         daemon=True).start()

    def run(self, topic, cfg, opts, output) -> None:
        from .story.pipeline import make_video

        def log(m: str) -> None:
            self.after(0, self.write, m)

        def prog(f: float) -> None:
            self.after(0, self.bar.configure, {"value": f})

        try:
            out = make_video(topic, cfg, opts, output, log=log, progress=prog)
        except Exception as exc:
            self.after(0, self.done, None, str(exc))
        else:
            self.after(0, self.done, out, None)

    def done(self, out, err) -> None:
        self.go.state(["!disabled"])
        if err:
            self.write("Erro: " + err)
            messagebox.showerror(TITLE, err)
        else:
            finished(self, out)


class PhotoTab(ttk.Frame):
    """Uma foto vira um vídeo com efeito 3D ou zoom."""

    def __init__(self, master) -> None:
        super().__init__(master, padding=12)
        self.image = tk.StringVar()
        self.output = tk.StringVar()
        self.duration = tk.DoubleVar(value=15.0)
        self.resolution = tk.StringVar(value="horizontal")
        self.effect = tk.StringVar(value="3d")
        self.music = tk.StringVar()
        self.music_start = tk.DoubleVar(value=0.0)
        self.music_chorus = tk.BooleanVar(value=True)
        self.status = tk.StringVar(value="Escolha uma imagem para começar.")

        ttk.Label(self, text="Imagem:").grid(row=0, column=0, sticky="w", **PAD)
        ttk.Entry(self, textvariable=self.image, width=50).grid(row=0, column=1, **PAD)
        ttk.Button(self, text="Procurar...", command=self.pick_image).grid(row=0, column=2, **PAD)
        ttk.Label(self, text="Salvar como:").grid(row=1, column=0, sticky="w", **PAD)
        ttk.Entry(self, textvariable=self.output, width=50).grid(row=1, column=1, **PAD)
        ttk.Button(self, text="Alterar...", command=self.pick_output).grid(row=1, column=2, **PAD)
        ttk.Label(self, text="Duração (s):").grid(row=2, column=0, sticky="w", **PAD)
        ttk.Spinbox(self, from_=1, to=600, increment=1, textvariable=self.duration, width=8).grid(
            row=2, column=1, sticky="w", **PAD)
        ttk.Label(self, text="Formato:").grid(row=3, column=0, sticky="w", **PAD)
        ttk.Combobox(self, textvariable=self.resolution, values=list(RESOLUTIONS), state="readonly",
                     width=14).grid(row=3, column=1, sticky="w", **PAD)
        ttk.Label(self, text="Efeito:").grid(row=4, column=0, sticky="w", **PAD)
        ttk.Combobox(self, textvariable=self.effect, values=list(EFFECTS), state="readonly",
                     width=14).grid(row=4, column=1, sticky="w", **PAD)
        ttk.Label(self, text="Música (opcional):").grid(row=5, column=0, sticky="w", **PAD)
        ttk.Entry(self, textvariable=self.music, width=50).grid(row=5, column=1, **PAD)
        ttk.Button(self, text="Arquivo...", command=self.pick_music).grid(row=5, column=2, **PAD)
        ttk.Label(self, text="Começar a música em (s):").grid(row=6, column=0, sticky="w", **PAD)
        row6 = ttk.Frame(self)
        row6.grid(row=6, column=1, sticky="w", **PAD)
        ttk.Spinbox(row6, from_=0, to=3600, increment=5, textvariable=self.music_start, width=8).pack(side="left")
        ttk.Checkbutton(row6, text="achar o refrão sozinho", variable=self.music_chorus).pack(side="left", padx=10)
        self.bar = ttk.Progressbar(self, length=420, maximum=1.0)
        self.bar.grid(row=7, column=0, columnspan=3, **PAD)
        ttk.Label(self, textvariable=self.status).grid(row=8, column=0, columnspan=3, sticky="w", **PAD)
        self.go = ttk.Button(self, text="Gerar vídeo", command=self.start)
        self.go.grid(row=9, column=0, columnspan=3, pady=8)

    def pick_music(self) -> None:
        f = filedialog.askopenfilename(title="Música", filetypes=[("Áudio", "*.mp3 *.wav *.m4a *.ogg *.aac *.flac"), ("Todos", "*.*")])
        if f:
            self.music.set(f)

    def pick_image(self) -> None:
        pattern = " ".join("*" + e for e in IMAGE_EXTENSIONS)
        path = filedialog.askopenfilename(title="Escolha a imagem", filetypes=[("Imagens", pattern), ("Todos", "*.*")])
        if path:
            self.image.set(path)
            self.output.set(default_output(path))

    def pick_output(self) -> None:
        path = filedialog.asksaveasfilename(title="Salvar vídeo", defaultextension=".mp4", filetypes=[("Vídeo MP4", "*.mp4")])
        if path:
            self.output.set(path)

    def start(self) -> None:
        image = self.image.get().strip()
        if not image:
            messagebox.showwarning(TITLE, "Escolha uma imagem primeiro.")
            return
        try:
            opts = VideoOptions(duration=float(self.duration.get()), resolution=self.resolution.get(),
                                effect=self.effect.get(), music=self.music.get().strip(),
                                music_start=float(self.music_start.get()),
                                music_chorus=bool(self.music_chorus.get()))
        except (tk.TclError, ValueError):
            messagebox.showwarning(TITLE, "Duração inválida.")
            return
        output = self.output.get().strip() or default_output(image)
        self.go.state(["disabled"])
        self.status.set("Gerando vídeo...")
        threading.Thread(target=self.run, args=(image, output, opts), daemon=True).start()

    def run(self, image: str, output: str, opts: VideoOptions) -> None:
        def prog(frac: float) -> None:
            self.after(0, self.bar.configure, {"value": frac})

        try:
            out = create_video(image, output, opts, progress=prog)
        except Exception as exc:
            self.after(0, self.done, None, str(exc))
        else:
            self.after(0, self.done, out, None)

    def done(self, out, err) -> None:
        self.go.state(["!disabled"])
        if err:
            self.status.set("Erro ao gerar o vídeo.")
            messagebox.showerror(TITLE, err)
            return
        self.status.set(f"Pronto: {out}")
        finished(self, out)


class SettingsTab(ttk.Frame):
    FIELDS = [
        ("llm_provider", "IA do roteiro (claude, openai, manual)", False),
        ("anthropic_api_key", "Chave da API do Claude", True),
        ("anthropic_model", "Modelo do Claude", False),
        ("openai_api_key", "Chave OpenAI (ou vazia p/ Ollama)", True),
        ("openai_base_url", "Endereço OpenAI/Ollama", False),
        ("openai_model", "Modelo OpenAI/Ollama", False),
        ("pexels_api_key", "Chave do Pexels (vídeos grátis)", True),
        ("voice", "Voz da narração", False),
        ("language", "Idioma do roteiro", False),
    ]

    def __init__(self, master) -> None:
        super().__init__(master, padding=12)
        from .story.tts import VOICES

        cfg = settings.load()
        self.vars: dict[str, tk.StringVar] = {}
        for i, (key, label, secret) in enumerate(self.FIELDS):
            ttk.Label(self, text=label + ":").grid(row=i, column=0, sticky="w", **PAD)
            var = tk.StringVar(value=str(cfg.get(key, "")))
            self.vars[key] = var
            if key == "llm_provider":
                w = ttk.Combobox(self, textvariable=var, values=["claude", "openai", "manual"], state="readonly", width=20)
            elif key == "voice":
                w = ttk.Combobox(self, textvariable=var, values=list(VOICES), width=34)
            else:
                w = ttk.Entry(self, textvariable=var, width=48, show="•" if secret else "")
            w.grid(row=i, column=1, sticky="w", **PAD)
        n = len(self.FIELDS)
        ttk.Label(
            self, justify="left", foreground="#555",
            text=("Chave do Claude: console.anthropic.com  |  Pexels (grátis): pexels.com/api\n"
                  "Ollama (IA local e grátis): ollama.com, use http://localhost:11434/v1\n"
                  "Sem chave do Pexels, o vídeo usa suas fotos ou fundos animados."),
        ).grid(row=n, column=0, columnspan=2, sticky="w", **PAD)
        ttk.Button(self, text="Salvar", command=self.save).grid(row=n + 1, column=0, columnspan=2, pady=8)

    def values(self) -> dict:
        cfg = settings.load()
        cfg.update({k: v.get().strip() for k, v in self.vars.items()})
        return cfg

    def save(self) -> None:
        settings.save(self.values())
        messagebox.showinfo(TITLE, "Configurações salvas.")


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(f"{TITLE} {__version__}")
        self.resizable(False, False)
        nb = ttk.Notebook(self)
        nb.pack(fill="both", expand=True)
        self.settings_tab = SettingsTab(nb)
        nb.add(StoryTab(nb, self), text="Vídeo de um tema (IA)")
        nb.add(PhotoTab(nb), text="Foto → vídeo")
        nb.add(self.settings_tab, text="Configurações")

    def config_values(self) -> dict:
        return self.settings_tab.values()


def main() -> int:
    App().mainloop()
    return 0
