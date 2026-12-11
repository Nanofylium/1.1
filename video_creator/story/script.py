"""Roteiro: um pedido vira cenas com narração e palavras-chave de busca."""

from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import dataclass, field

WORDS_PER_SECOND = 2.4  # ritmo médio de narração em português


@dataclass
class Scene:
    narration: str
    keywords: list[str] = field(default_factory=list)  # em inglês, para o banco de vídeos


@dataclass
class Script:
    title: str
    scenes: list[Scene]


PROMPT = """Você é roteirista de vídeos curtos. Escreva o roteiro de um vídeo sobre o pedido abaixo.

Pedido: {topic}

Regras:
- Idioma da narração: {language}.
- Duração total de cerca de {seconds} segundos de fala (cerca de {words} palavras no total).
- Divida em {scenes} cenas. Cada cena tem 1 a 3 frases curtas e naturais para narração.
- A primeira cena prende a atenção; a última fecha com uma conclusão ou chamada.
- Para cada cena, dê de 2 a 3 palavras-chave EM INGLÊS para buscar vídeos de banco (coisas visíveis e concretas, ex.: "city night", "coffee cup").
- Não use emojis, hashtags, marcações ou instruções de câmera na narração.

Responda SOMENTE com JSON neste formato:
{{"title": "...", "scenes": [{{"narration": "...", "keywords": ["...", "..."]}}]}}"""


def build_prompt(topic: str, seconds: int, language: str) -> str:
    words = int(seconds * WORDS_PER_SECOND)
    scenes = max(3, min(12, round(seconds / 7)))
    return PROMPT.format(topic=topic, language=language, seconds=seconds, words=words, scenes=scenes)


def parse_script(text: str) -> Script:
    """Aceita o JSON da IA mesmo com texto ou ``` em volta."""
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("A IA não devolveu um roteiro em JSON.")
    data = json.loads(m.group(0))
    scenes = []
    for s in data.get("scenes", []):
        narration = str(s.get("narration", "")).strip()
        if not narration:
            continue
        kws = [str(k).strip() for k in s.get("keywords", []) if str(k).strip()]
        scenes.append(Scene(narration, kws))
    if not scenes:
        raise ValueError("O roteiro veio sem cenas.")
    return Script(str(data.get("title", "")).strip() or "Vídeo", scenes)


def manual_script(text: str, title: str = "") -> Script:
    """Texto do próprio usuário: cada parágrafo vira uma cena.

    Palavras-chave opcionais no fim do parágrafo entre colchetes: [ocean, waves]
    Um parágrafo começando com "#" define o título.
    """
    scenes = []
    for para in re.split(r"\n\s*\n", text.strip()):
        para = " ".join(para.split())
        if not para:
            continue
        if para.startswith("#"):
            title = title or para.lstrip("#").strip()
            continue
        kws: list[str] = []
        m = re.search(r"\[([^\]]+)\]\s*$", para)
        if m:
            kws = [k.strip() for k in m.group(1).split(",") if k.strip()]
            para = para[: m.start()].strip()
        scenes.append(Scene(para, kws))
    if not scenes:
        raise ValueError("Escreva o texto da narração.")
    if not title:
        first = scenes[0].narration
        title = first if len(first) <= 60 else first[:60].rsplit(" ", 1)[0] + "..."
    return Script(title, scenes)


def to_text(script: Script) -> str:
    """Roteiro em texto editável (o mesmo formato que manual_script lê)."""
    parts = ["# " + script.title]
    for sc in script.scenes:
        parts.append(sc.narration + (f" [{', '.join(sc.keywords)}]" if sc.keywords else ""))
    return "\n\n".join(parts) + "\n"


def _post_json(url: str, headers: dict, payload: dict, timeout: int = 120) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"content-type": "application/json", **headers},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "replace")[:500]
        raise RuntimeError(f"Erro da IA ({e.code}): {body}") from None


def ask_claude(prompt: str, api_key: str, model: str) -> str:
    if not api_key:
        raise RuntimeError("Falta a chave da API do Claude (Configurações).")
    data = _post_json(
        "https://api.anthropic.com/v1/messages",
        {"x-api-key": api_key, "anthropic-version": "2023-06-01"},
        {"model": model, "max_tokens": 4000, "messages": [{"role": "user", "content": prompt}]},
    )
    return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")


def ask_openai(prompt: str, api_key: str, base_url: str, model: str) -> str:
    """Qualquer API compatível com OpenAI: OpenAI, Ollama (local), DeepSeek, Groq..."""
    headers = {"authorization": f"Bearer {api_key}"} if api_key else {}
    data = _post_json(
        base_url.rstrip("/") + "/chat/completions",
        headers,
        {"model": model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.8},
    )
    return data["choices"][0]["message"]["content"]


def write_script(topic: str, seconds: int, cfg: dict) -> Script:
    prompt = build_prompt(topic, seconds, cfg.get("language", "português do Brasil"))
    provider = cfg.get("llm_provider", "claude")
    if provider == "claude":
        text = ask_claude(prompt, cfg.get("anthropic_api_key", ""), cfg.get("anthropic_model", ""))
    elif provider == "openai":
        text = ask_openai(
            prompt, cfg.get("openai_api_key", ""), cfg.get("openai_base_url", ""), cfg.get("openai_model", "")
        )
    else:
        return manual_script(topic)
    return parse_script(text)
