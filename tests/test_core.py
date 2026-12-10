import json
import subprocess

import pytest
from PIL import Image

from video_creator.core import EFFECTS, RESOLUTIONS, VideoOptions, build_filter, create_video, ffmpeg_path


def probe(path):
    # ffmpeg -i imprime a duração/resolução no stderr
    out = subprocess.run([ffmpeg_path(), "-hide_banner", "-i", str(path)], capture_output=True, text=True).stderr
    return out


@pytest.mark.parametrize("effect", EFFECTS)
def test_filter_builds(effect):
    for res in RESOLUTIONS:
        assert "zoompan" in build_filter(VideoOptions(effect=effect, resolution=res))


def test_invalid_options():
    with pytest.raises(ValueError):
        build_filter(VideoOptions(effect="explodir"))
    with pytest.raises(ValueError):
        build_filter(VideoOptions(resolution="8k"))


def test_missing_image(tmp_path):
    with pytest.raises(FileNotFoundError):
        create_video(str(tmp_path / "nao_existe.jpg"))


@pytest.mark.parametrize("res", ["vertical", "horizontal"])
def test_creates_video(tmp_path, res):
    img = tmp_path / "foto.png"
    Image.new("RGB", (640, 480), (200, 80, 40)).save(img)
    seen = []
    out = create_video(str(img), opts=VideoOptions(duration=2, resolution=res, fps=10), progress=seen.append)
    info = probe(out)
    w, h = RESOLUTIONS[res]
    assert f"{w}x{h}" in info
    assert "Duration: 00:00:02.00" in info
    assert seen and seen[-1] == 1.0
