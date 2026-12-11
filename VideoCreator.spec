# -*- mode: python ; coding: utf-8 -*-
# Gera dist/VideoCreator.exe (um único arquivo, com ffmpeg embutido).
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

import os

datas = collect_data_files("imageio_ffmpeg", includes=["binaries/*"])
model = os.path.join("models", "depth_anything_v2_small.onnx")
if not os.path.isfile(model):
    raise SystemExit("Falta " + model + " (rode build.bat ou baixe o modelo antes)")
datas.append((model, "models"))
binaries = collect_dynamic_libs("imageio_ffmpeg")

a = Analysis(
    ["run.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=["video_creator.gui", "video_creator.cli", "video_creator.parallax"],
    excludes=["pytest", "matplotlib", "scipy", "pandas"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="VideoCreator",
    console=False,
    upx=False,
)
