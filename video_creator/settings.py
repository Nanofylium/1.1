"""Configurações salvas (chaves de API etc.) em %APPDATA%\\VideoCreator\\config.json."""

from __future__ import annotations

import json
import os

DEFAULTS = {
    "llm_provider": "claude",  # claude | openai | manual
    "anthropic_api_key": "",
    "anthropic_model": "claude-sonnet-5-5",
    "openai_api_key": "",
    "openai_base_url": "https://api.openai.com/v1",  # Ollama: http://localhost:11434/v1
    "openai_model": "gpt-4o-mini",
    "pexels_api_key": "",
    "voice": "pt-BR-FranciscaNeural",
    "language": "português do Brasil",
}

ENV = {
    "anthropic_api_key": "ANTHROPIC_API_KEY",
    "openai_api_key": "OPENAI_API_KEY",
    "pexels_api_key": "PEXELS_API_KEY",
}


def config_path() -> str:
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, "VideoCreator", "config.json")


def load() -> dict:
    cfg = dict(DEFAULTS)
    try:
        with open(config_path(), encoding="utf-8") as f:
            cfg.update({k: v for k, v in json.load(f).items() if k in DEFAULTS})
    except (OSError, ValueError):
        pass
    for key, env in ENV.items():
        if not cfg.get(key) and os.environ.get(env):
            cfg[key] = os.environ[env]
    return cfg


def save(cfg: dict) -> None:
    path = config_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump({k: cfg.get(k, v) for k, v in DEFAULTS.items()}, f, ensure_ascii=False, indent=2)
