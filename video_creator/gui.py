"""Janela simples (Tkinter) para escolher a imagem e gerar o vídeo."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import __version__
from .core import EFFECTS, IMAGE_EXTENSIONS, RESOLUTIONS, VideoOptions, create_video, default_output


class App(tk.Tk):
    def __init__(self) -> None:
        super().__init__()
        self.title(f"Video Creator {__version__}")
        self.resizable(False, False)

        self.image = tk.StringVar()
        self.output = tk.StringVar()
        self.duration = tk.DoubleVar(value=15.0)
        self.resolution = tk.StringVar(value="horizontal")
        self.effect = tk.StringVar(value="zoom-in")
        self.status = tk.StringVar(value="Escolha uma imagem para começar.")

        pad = {"padx": 8, "pady": 4}
        f = ttk.Frame(self, padding=12)
        f.grid()

        ttk.Label(f, text="Imagem:").grid(row=0, column=0, sticky="w", **pad)
        ttk.Entry(f, textvariable=self.image, width=50).grid(row=0, column=1, **pad)
        ttk.Button(f, text="Procurar...", command=self.pick_image).grid(row=0, column=2, **pad)

        ttk.Label(f, text="Salvar como:").grid(row=1, column=0, sticky="w", **pad)
        ttk.Entry(f, textvariable=self.output, width=50).grid(row=1, column=1, **pad)
        ttk.Button(f, text="Alterar...", command=self.pick_output).grid(row=1, column=2, **pad)

        ttk.Label(f, text="Duração (s):").grid(row=2, column=0, sticky="w", **pad)
        ttk.Spinbox(f, from_=1, to=600, increment=1, textvariable=self.duration, width=8).grid(
            row=2, column=1, sticky="w", **pad
        )

        ttk.Label(f, text="Formato:").grid(row=3, column=0, sticky="w", **pad)
        ttk.Combobox(
            f, textvariable=self.resolution, values=list(RESOLUTIONS), state="readonly", width=14
        ).grid(row=3, column=1, sticky="w", **pad)

        ttk.Label(f, text="Efeito:").grid(row=4, column=0, sticky="w", **pad)
        ttk.Combobox(
            f, textvariable=self.effect, values=list(EFFECTS), state="readonly", width=14
        ).grid(row=4, column=1, sticky="w", **pad)

        self.bar = ttk.Progressbar(f, length=420, maximum=1.0)
        self.bar.grid(row=5, column=0, columnspan=3, **pad)
        ttk.Label(f, textvariable=self.status).grid(row=6, column=0, columnspan=3, sticky="w", **pad)

        self.go = ttk.Button(f, text="Gerar vídeo", command=self.start)
        self.go.grid(row=7, column=0, columnspan=3, pady=8)

    def pick_image(self) -> None:
        pattern = " ".join("*" + e for e in IMAGE_EXTENSIONS)
        path = filedialog.askopenfilename(
            title="Escolha a imagem", filetypes=[("Imagens", pattern), ("Todos", "*.*")]
        )
        if path:
            self.image.set(path)
            self.output.set(default_output(path))

    def pick_output(self) -> None:
        path = filedialog.asksaveasfilename(
            title="Salvar vídeo", defaultextension=".mp4", filetypes=[("Vídeo MP4", "*.mp4")]
        )
        if path:
            self.output.set(path)

    def start(self) -> None:
        image = self.image.get().strip()
        if not image:
            messagebox.showwarning("Video Creator", "Escolha uma imagem primeiro.")
            return
        try:
            opts = VideoOptions(
                duration=float(self.duration.get()),
                resolution=self.resolution.get(),
                effect=self.effect.get(),
            )
        except (tk.TclError, ValueError):
            messagebox.showwarning("Video Creator", "Duração inválida.")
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

    def done(self, out: str | None, err: str | None) -> None:
        self.go.state(["!disabled"])
        if err:
            self.status.set("Erro ao gerar o vídeo.")
            messagebox.showerror("Video Creator", err)
            return
        self.status.set(f"Pronto: {out}")
        if messagebox.askyesno("Video Creator", "Vídeo criado! Abrir a pasta?"):
            open_folder(os.path.dirname(os.path.abspath(out)))


def open_folder(path: str) -> None:
    if sys.platform == "win32":
        os.startfile(path)  # type: ignore[attr-defined]
    elif sys.platform == "darwin":
        subprocess.Popen(["open", path])
    else:
        subprocess.Popen(["xdg-open", path])


def main() -> int:
    App().mainloop()
    return 0
