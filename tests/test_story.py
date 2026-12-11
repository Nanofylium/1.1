import os
import subprocess

import pytest
from PIL import Image

from video_creator.core import ffmpeg_path
from video_creator.story import media, script, tts
from video_creator.story.pipeline import StoryOptions, make_video, slug
from video_creator.story.script import Scene, Script


def probe(path):
    return subprocess.run([ffmpeg_path(), "-hide_banner", "-i", str(path)], capture_output=True, text=True).stderr


def fake_speaker(text, base):
    path = base + ".m4a"
    d = max(1.0, len(text.split()) / 2.4)
    subprocess.run(
        [ffmpeg_path(), "-y", "-loglevel", "error", "-f", "lavfi", "-i", f"sine=frequency=440:duration={d}",
         "-c:a", "aac", path],
        check=True,
    )
    words = [tts.Word(w, i / 2.4, (i + 0.9) / 2.4) for i, w in enumerate(text.split())]
    return tts.Speech(path, d, words)


def test_parse_script_with_noise():
    s = script.parse_script('Aqui está:\n```json\n{"title":"Mar","scenes":[{"narration":"O mar.","keywords":["sea"]},{"narration":""}]}\n```')
    assert s.title == "Mar"
    assert [x.narration for x in s.scenes] == ["O mar."]
    assert s.scenes[0].keywords == ["sea"]


def test_parse_script_errors():
    with pytest.raises(ValueError):
        script.parse_script("sem json")
    with pytest.raises(ValueError):
        script.parse_script('{"title":"x","scenes":[]}')


def test_manual_script_keywords():
    s = script.manual_script("Primeira cena. [ocean, waves]\n\n  Segunda\n cena.  ")
    assert len(s.scenes) == 2
    assert s.scenes[0].keywords == ["ocean", "waves"]
    assert s.scenes[1].narration == "Segunda cena."


def test_prompt_scales_with_duration():
    assert "60 segundos" in script.build_prompt("x", 60, "pt")
    assert "Divida em 3 cenas" in script.build_prompt("x", 10, "pt")


def test_claude_request(monkeypatch):
    seen = {}

    def fake_post(url, headers, payload, timeout=120):
        seen.update(url=url, headers=headers, payload=payload)
        return {"content": [{"type": "text", "text": '{"title":"A","scenes":[{"narration":"B.","keywords":["c"]}]}'}]}

    monkeypatch.setattr(script, "_post_json", fake_post)
    s = script.write_script("tema", 30, {"llm_provider": "claude", "anthropic_api_key": "k", "anthropic_model": "m"})
    assert s.scenes[0].narration == "B."
    assert seen["url"].endswith("/v1/messages")
    assert seen["headers"]["x-api-key"] == "k"
    assert seen["payload"]["model"] == "m"


def test_openai_request(monkeypatch):
    def fake_post(url, headers, payload, timeout=120):
        assert url == "http://localhost:11434/v1/chat/completions"
        assert headers == {}
        return {"choices": [{"message": {"content": '{"title":"A","scenes":[{"narration":"B."}]}'}}]}

    monkeypatch.setattr(script, "_post_json", fake_post)
    cfg = {"llm_provider": "openai", "openai_api_key": "", "openai_base_url": "http://localhost:11434/v1/", "openai_model": "llama3"}
    assert script.write_script("tema", 30, cfg).title == "A"


def test_missing_claude_key():
    with pytest.raises(RuntimeError):
        script.write_script("tema", 30, {"llm_provider": "claude", "anthropic_api_key": ""})


def test_caption_chunks_timed_and_untimed():
    text = "Olá mundo! Isto é um teste, bem longo de legendas para ver."
    words = [tts.Word(w.strip("!,."), i * 0.4, i * 0.4 + 0.3) for i, w in enumerate(text.split())]
    chunks = tts.caption_chunks(text, tts.Speech("x", 5.0, words))
    assert chunks[0][2] == "Olá mundo!"
    assert " ".join(c[2] for c in chunks) == text
    assert all(a < b for a, b, _, _ in chunks)
    assert [w[0] for w in chunks[0][3]] == ["Olá", "mundo!"]
    untimed = tts.caption_chunks(text, tts.Speech("x", 6.0, []))
    assert untimed[-1][1] == pytest.approx(6.0)
    assert untimed[0][3] == []


def test_caption_png_highlight(tmp_path):
    from PIL import Image as I

    from video_creator.story.render import HIGHLIGHT, caption_png

    path, x, y = caption_png("uma legenda curta", (1920, 1080), str(tmp_path / "a.png"), highlight=1)
    img = I.open(path).convert("RGBA")
    assert 0 < x < 1920 / 2 and y > 1080 / 2
    assert img.width < 1920 and img.height < 300
    import numpy as np

    arr = np.asarray(img)[..., :3].reshape(-1, 3)
    yellow = int((arr == np.array(HIGHLIGHT[:3])).all(axis=1).sum())
    assert yellow > 50


def test_pick_file():
    files = [
        {"link": "a", "width": 640, "height": 360, "file_type": "video/mp4"},
        {"link": "b", "width": 1920, "height": 1080, "file_type": "video/mp4"},
        {"link": "c", "width": 3840, "height": 2160, "file_type": "video/mp4"},
    ]
    assert media.pick_file(files, 1920, 1080)["link"] == "b"
    assert media.pick_file(files[:1], 1920, 1080)["link"] == "a"


def test_slug():
    assert slug("Energia: o futuro?") == "Energia_o_futuro"


@pytest.mark.parametrize("res", ["horizontal", "vertical"])
def test_story_video(tmp_path, res):
    s = Script("Teste de vídeo", [Scene("Primeira cena do vídeo, com legenda."), Scene("Segunda cena. Fim.")])
    logs, prog = [], []
    out = make_video("x", {}, StoryOptions(resolution=res, fps=10), str(tmp_path / "v.mp4"),
                     log=logs.append, progress=prog.append, script=s, speaker=fake_speaker)
    info = probe(out)
    assert ("1920x1080" if res == "horizontal" else "1080x1920") in info
    assert "Audio: aac" in info
    assert prog[-1] == 1.0
    assert any("Pronto" in m for m in logs)


def test_story_with_own_media_and_music(tmp_path):
    folder = tmp_path / "midia"
    folder.mkdir()
    Image.new("RGB", (800, 600), (200, 50, 50)).save(folder / "1.jpg")
    music = tmp_path / "m.m4a"
    subprocess.run([ffmpeg_path(), "-y", "-loglevel", "error", "-f", "lavfi", "-i", "sine=frequency=220:duration=2",
                    "-c:a", "aac", str(music)], check=True)
    s = Script("Fotos", [Scene("Uma foto minha."), Scene("Outra cena.")])
    opts = StoryOptions(resolution="quadrado", fps=10, media_folder=str(folder), music=str(music), image_effect="zoom-in")
    out = make_video("x", {}, opts, str(tmp_path / "v.mp4"), log=lambda m: None, script=s, speaker=fake_speaker)
    assert "1080x1080" in probe(out)


def test_edge_tts_online(tmp_path):
    try:
        sp = tts.edge_tts_speak("Olá, este é um teste de narração.", "pt-BR-FranciscaNeural", str(tmp_path / "v.mp3"))
    except Exception as exc:
        pytest.skip(f"edge-tts indisponível: {exc}")
    assert sp.duration > 1
    assert len(sp.words) >= 5


def test_script_text_roundtrip():
    s = Script("Meu título", [Scene("Cena um.", ["sea", "sky"]), Scene("Cena dois.")])
    back = script.manual_script(script.to_text(s))
    assert back.title == "Meu título"
    assert [(x.narration, x.keywords) for x in back.scenes] == [("Cena um.", ["sea", "sky"]), ("Cena dois.", [])]


def test_guess_keywords():
    kws = media.guess_keywords("Você sabia que o oceano Atlântico guarda montanhas gigantes?")
    assert "atlântico" in kws and "você" not in kws and len(kws) == 3


def test_pexels_video_then_photo(tmp_path, monkeypatch):
    px = media.Pexels("k", str(tmp_path), (1920, 1080))
    calls = []

    def fake_get(endpoint, query, locale):
        calls.append((endpoint, query, locale))
        if endpoint == "videos/search":
            return {"videos": []}
        return {"photos": [{"id": 7, "src": {"large2x": "http://x/foto.jpg"}}]}

    monkeypatch.setattr(px, "_get", fake_get)
    monkeypatch.setattr(px, "download", lambda url, ext=".mp4": str(tmp_path / ("f" + ext)))
    assert px.find(["ocean"], 5, "pt-BR") is None
    assert px.find_photo(["ocean"], "pt-BR").endswith(".jpg")
    assert calls[0] == ("videos/search", "ocean", "pt-BR")
    assert px.find_photo(["ocean"]) is None  # não repete a mesma foto


def test_pexels_picks_video(tmp_path, monkeypatch):
    px = media.Pexels("k", str(tmp_path), (1080, 1920))
    vid = {"id": 1, "duration": 10, "video_files": [{"link": "http://x/v.mp4", "width": 1080, "height": 1920, "file_type": "video/mp4"}]}
    monkeypatch.setattr(px, "_get", lambda e, q, l: {"videos": [vid]})
    monkeypatch.setattr(px, "download", lambda url, ext=".mp4": url)
    assert px.find(["city", "night"], 5) == "http://x/v.mp4"
    assert px.find(["city"], 5) is None  # já usado
