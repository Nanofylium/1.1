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
        os.makedirs(cache, exist_ok=True)

    def search(self, query: str, min_seconds: float) -> list[dict]:
        q = urllib.parse.urlencode(
            {"query": query, "per_page": 15, "orientation": orientation(self.w, self.h)}
        )
        req = urllib.request.Request(
            "https://api.pexels.com/videos/search?" + q, headers={"authorization": self.key, **_UA}
        )
        with urllib.request.urlopen(req, timeout=30) as r:
            data = json.loads(r.read().decode("utf-8"))
        vids = [v for v in data.get("videos", []) if v.get("id") not in self.used]
        long_enough = [v for v in vids if (v.get("duration") or 0) >= min_seconds]
        return long_enough or vids

    def download(self, url: str) -> str:
        name = hashlib.sha1(url.encode()).hexdigest()[:16] + ".mp4"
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

    def find(self, keywords: list[str], min_seconds: float) -> Optional[str]:
        queries = [" ".join(keywords[:2])] + keywords if keywords else []
        for q in queries:
            if not q.strip():
                continue
            try:
                vids = self.search(q, min_seconds)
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
