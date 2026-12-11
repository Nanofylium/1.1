import os
import subprocess

import pytest
from PIL import Image

import numpy as np

from video_creator import depth
from video_creator.core import EFFECTS, RESOLUTIONS, VideoOptions, build_filter, create_video, ffmpeg_path


def probe(path):
    # ffmpeg -i imprime a duração/resolução no stderr
    out = subprocess.run([ffmpeg_path(), "-hide_banner", "-i", str(path)], capture_output=True, text=True).stderr
    return out


@pytest.mark.parametrize("effect", [e for e in EFFECTS if e != "3d"])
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
    out = create_video(str(img), opts=VideoOptions(duration=2, resolution=res, fps=10, effect="zoom-in"), progress=seen.append)
    info = probe(out)
    w, h = RESOLUTIONS[res]
    assert f"{w}x{h}" in info
    assert "Duration: 00:00:02.00" in info
    assert seen and seen[-1] == 1.0


def fake_depth(img):
    w, h = img.size
    yy, xx = np.mgrid[0:h, 0:w]
    return ((xx - w / 2) ** 2 + (yy - h / 2) ** 2 < (h / 3) ** 2).astype(np.float32)


@pytest.mark.parametrize("res", ["vertical", "quadrado"])
def test_creates_3d_video(tmp_path, res):
    img = tmp_path / "foto.jpg"
    Image.new("RGB", (900, 600), (40, 90, 160)).save(img)
    seen = []
    out = create_video(str(img), opts=VideoOptions(duration=2, resolution=res, fps=10), progress=seen.append, depth_fn=fake_depth)
    info = probe(out)
    w, h = RESOLUTIONS[res]
    assert f"{w}x{h}" in info
    assert "Duration: 00:00:02.00" in info
    assert seen[-1] == 1.0


def test_3d_frames_move():
    from video_creator.parallax import compose, render_frame

    rng = np.random.default_rng(0)
    img = Image.fromarray(rng.integers(0, 255, (300, 400, 3), dtype=np.uint8))
    src, dmap = compose(img, fake_depth(img), 320, 240)
    gy, gx = np.mgrid[0:240, 0:320].astype(np.float32)
    a = render_frame(src, dmap, gx, gy, 0.0, 0.05)
    b = render_frame(src, dmap, gx, gy, 0.25, 0.05)
    assert a.shape == (240, 320, 3)
    assert np.abs(a.astype(int) - b.astype(int)).mean() > 5


def _has_model():
    try:
        depth.model_path(download=False)
        return True
    except FileNotFoundError:
        return False


@pytest.mark.skipif(not _has_model(), reason="modelo de profundidade não baixado")
def test_real_depth_model():
    # metade de cima clara e lisa (céu), metade de baixo com textura (chão perto)
    rng = np.random.default_rng(1)
    arr = np.zeros((480, 640, 3), dtype=np.uint8)
    arr[:240] = (170, 200, 240)
    arr[240:] = rng.integers(40, 120, (240, 640, 3), dtype=np.uint8)
    d = depth.estimate_depth(Image.fromarray(arr))
    assert d.ndim == 2 and d.min() >= 0 and d.max() <= 1
    assert d.std() > 0.05


def test_video_with_music(tmp_path):
    img = tmp_path / "capa.png"
    Image.new("RGB", (600, 600), (20, 20, 20)).save(img)
    music = tmp_path / "faixa.m4a"
    subprocess.run([ffmpeg_path(), "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=330:duration=10",
                    "-c:a", "aac", str(music)], check=True)
    out = create_video(str(img), str(tmp_path / "v.mp4"),
                       VideoOptions(duration=3, resolution="quadrado", fps=10, effect="zoom-in",
                                    music=str(music), music_start=2))
    info = probe(out)
    assert "1080x1080" in info and "Audio: aac" in info
    assert "Duration: 00:00:03.0" in info
    assert not os.path.exists(str(tmp_path / "v.sem_audio.mp4"))


def test_missing_music(tmp_path):
    img = tmp_path / "capa.png"
    Image.new("RGB", (60, 60)).save(img)
    with pytest.raises(FileNotFoundError):
        create_video(str(img), opts=VideoOptions(music=str(tmp_path / "nada.mp3")))
