"""Busca de vídeos de banco gratuitos (Pexels) e uso de fotos/vídeos do próprio usuário."""

from __future__ import annotations

import hashlib
import json
import os
import urllib.parse
import urllib.request
from typing import Optional

from ..core import IMAGE_EXTENSIONS

VIDEO_EXTENSIONS = (".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi")
_UA = {"user-agent": "VideoCreator/1.0"}


def orientation(w: int, h: int) -> str:
    return "landscape" if w > h else "portrait" if h > w else "square"


def pick_file(files: list[dict], w: int, h: int) -> Optional[dict]:
    """Escolhe a versão do vídeo com resolução suficiente e menor tamanho."""
    need = min(w, h)
    mp4 = [f for f in files if f.get("link") and "mp4" in (f.get("file_type") or "mp4")]
    good = [f for f in mp4 if min(f.get("width") or 0, f.get("height") or 0) >= need]
    if good:
        return min(good, key=lambda f: (f.get("width") or 0) * (f.get("height") or 0))
    return max(mp4, key=lambda f: (f.get("width") or 0) * (f.get("height") or 0), default=None)


class Pexels:
    def __init__(self, api_key: str, cache: str, size: tuple[int, int]):
        self.key = api_key
        self.cache = cache
        self.w, self.h = size
        self.used: set[int] = set()
        self.used_photos: set[int] = set()
        os.makedirs(cache, exist_ok=True)

    def _get(self, endpoint: str, query: str, locale: str) -> dict:
        params = {"query": query, "per_page": 15, "orientation": orientation(self.w, self.h)}
        if locale:
            params["locale"] = locale
        req = urllib.request.Request(
            f"https://api.pexels.com/{endpoint}?" + urllib.parse.urlencode(params),
            headers={"authorization": self.key, **_UA},
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode("utf-8"))

    def search(self, query: str, min_seconds: float, locale: str = "") -> list[dict]:
        data = self._get("videos/search", query, locale)
        vids = [v for v in data.get("videos", []) if v.get("id") not in self.used]
        long_enough = [v for v in vids if (v.get("duration") or 0) >= min_seconds]
        return long_enough or vids

    def download(self, url: str, ext: str = ".mp4") -> str:
        name = hashlib.sha1(url.encode()).hexdigest()[:16] + ext
        path = os.path.join(self.cache, name)
        if not os.path.isfile(path):
            req = urllib.request.Request(url, headers=_UA)
            with urllib.request.urlopen(req, timeout=120) as r, open(path + ".part", "wb") as f:
                while True:
                    buf = r.read(1 << 20)
                    if not buf:
                        break
                    f.write(buf)
            os.replace(path + ".part", path)
        return path

    def find(self, keywords: list[str], min_seconds: float, locale: str = "") -> Optional[str]:
        """Melhor vídeo para as palavras-chave (ou None)."""
        for q in _queries(keywords):
            try:
                vids = self.search(q, min_seconds, locale)
            except Exception:
                continue
            for v in vids:
                f = pick_file(v.get("video_files", []), self.w, self.h)
                if f:
                    try:
                        path = self.download(f["link"])
                    except Exception:
                        continue
                    self.used.add(v.get("id"))
                    return path
        return None

    def find_photo(self, keywords: list[str], locale: str = "") -> Optional[str]:
        """Reserva: uma foto (que depois ganha o efeito 3D)."""
        for q in _queries(keywords):
            try:
                photos = self._get("v1/search", q, locale).get("photos", [])
            except Exception:
                continue
            for p in photos:
                if p.get("id") in self.used_photos:
                    continue
                src = p.get("src") or {}
                url = src.get("large2x") or src.get("original") or src.get("large")
                if not url:
                    continue
                try:
                    path = self.download(url, ".jpg")
                except Exception:
                    continue
                self.used_photos.add(p.get("id"))
                return path
        return None


def _queries(keywords: list[str]) -> list[str]:
    qs = [" ".join(keywords[:2])] + list(keywords) if keywords else []
    seen, out = set(), []
    for q in qs:
        q = q.strip()
        if q and q.lower() not in seen:
            seen.add(q.lower())
            out.append(q)
    return out


_STOP = set("""a o as os um uma uns umas de do da dos das em no na nos nas por para pelo pela com sem
que se e é ou mas mais menos muito muita muitos muitas como quando onde porque isso isto esse essa este
esta aquele aquela seu sua seus suas meu minha nosso nossa você vocês ele ela eles elas eu nós ao aos à às
já não sim também ainda sobre entre até depois antes cada todo toda todos todas ser estar ter tem têm foi
são está estão era pode podem vai vão sabia hoje melhor""".split())


def guess_keywords(text: str, n: int = 3) -> list[str]:
    """Palavras-chave simples (no idioma do texto) quando o roteiro não traz nenhuma."""
    words = [w.strip(".,!?;:\"'()[]").lower() for w in text.split()]
    words = [w for w in words if len(w) > 3 and w not in _STOP and w.isalpha()]
    ranked = sorted(dict.fromkeys(words), key=lambda w: -len(w))
    return ranked[:n]


def local_media(folder: str) -> list[str]:
    """Fotos e vídeos de uma pasta, em ordem alfabética."""
    if not folder or not os.path.isdir(folder):
        return []
    exts = IMAGE_EXTENSIONS + VIDEO_EXTENSIONS
    return sorted(
        os.path.join(folder, n) for n in os.listdir(folder) if n.lower().endswith(exts)
    )


def is_video(path: str) -> bool:
    return path.lower().endswith(VIDEO_EXTENSIONS)
