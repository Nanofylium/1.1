"""Estimativa de profundidade (Depth Anything V2 Small, ONNX, licença Apache-2.0)."""

from __future__ import annotations

import os
import sys
import urllib.request
from typing import Callable, Optional

import numpy as np
from PIL import Image

MODEL_NAME = "depth_anything_v2_small.onnx"
MODEL_URL = (
    "https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/main/onnx/model.onnx"
)
INPUT_SIZE = 518  # múltiplo de 14, tamanho nativo do modelo
_MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32)
_STD = np.array([0.229, 0.224, 0.225], dtype=np.float32)


def _candidates() -> list[str]:
    dirs = []
    if hasattr(sys, "_MEIPASS"):  # dentro do .exe
        dirs.append(os.path.join(sys._MEIPASS, "models"))  # type: ignore[attr-defined]
    dirs.append(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models"))
    dirs.append(cache_dir())
    return [os.path.join(d, MODEL_NAME) for d in dirs]


def cache_dir() -> str:
    base = os.environ.get("LOCALAPPDATA") or os.path.join(os.path.expanduser("~"), ".cache")
    return os.path.join(base, "VideoCreator")


def model_path(download: bool = True) -> str:
    for p in _candidates():
        if os.path.isfile(p):
            return p
    if not download:
        raise FileNotFoundError("Modelo de profundidade não encontrado.")
    dest = os.path.join(cache_dir(), MODEL_NAME)
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    tmp = dest + ".part"
    urllib.request.urlretrieve(MODEL_URL, tmp)
    os.replace(tmp, dest)
    return dest


_session = None


def _get_session():
    global _session
    if _session is None:
        import onnxruntime as ort

        opts = ort.SessionOptions()
        opts.log_severity_level = 3
        _session = ort.InferenceSession(
            model_path(), sess_options=opts, providers=["CPUExecutionProvider"]
        )
    return _session


def estimate_depth(img: Image.Image) -> np.ndarray:
    """Devolve um mapa de profundidade 518x518, de 0 (longe) a 1 (perto)."""
    sess = _get_session()
    x = img.convert("RGB").resize((INPUT_SIZE, INPUT_SIZE), Image.BICUBIC)
    arr = (np.asarray(x, dtype=np.float32) / 255.0 - _MEAN) / _STD
    arr = arr.transpose(2, 0, 1)[None].astype(np.float32)
    out = sess.run(None, {sess.get_inputs()[0].name: arr})[0]
    d = np.squeeze(out).astype(np.float32)
    return normalize(d)


def normalize(d: np.ndarray) -> np.ndarray:
    lo, hi = np.percentile(d, 2), np.percentile(d, 98)
    if hi - lo < 1e-6:
        return np.zeros_like(d, dtype=np.float32)
    return np.clip((d - lo) / (hi - lo), 0.0, 1.0).astype(np.float32)


DepthFn = Callable[[Image.Image], np.ndarray]


def depth_or_default(fn: Optional[DepthFn]) -> DepthFn:
    return fn or estimate_depth
