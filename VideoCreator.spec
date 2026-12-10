# -*- mode: python ; coding: utf-8 -*-
# Gera dist/VideoCreator.exe (um único arquivo, com ffmpeg embutido).
from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs

datas = collect_data_files("imageio_ffmpeg", includes=["binaries/*"])
binaries = collect_dynamic_libs("imageio_ffmpeg")

a = Analysis(
    ["run.py"],
    pathex=["."],
    binaries=binaries,
    datas=datas,
    hiddenimports=["video_creator.gui", "video_creator.cli"],
    excludes=["PIL", "numpy", "pytest"],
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
