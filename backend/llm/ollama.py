from __future__ import annotations

import json
import logging
from typing import Any

import httpx

from backend.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class OllamaClient:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()

    async def generate(self, prompt: str, *, temperature: float = 0.1) -> str:
        payload = {
            "model": self.settings.ollama_model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_gpu": -1,
            },
        }
        async with httpx.AsyncClient(base_url=self.settings.ollama_base_url, timeout=90) as client:
            response = await client.post("/api/generate", json=payload)
            response.raise_for_status()
            data = response.json()
            return str(data.get("response", "")).strip()

    async def generate_json(self, prompt: str, *, fallback: dict[str, Any]) -> dict[str, Any]:
        try:
            text = await self.generate(prompt)
            return self._parse_json(text)
        except Exception as exc:
            logger.warning("LLM JSON call failed; using fallback: %s", exc)
            return fallback

    def _parse_json(self, text: str) -> dict[str, Any]:
        cleaned = text.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            cleaned = cleaned.replace("json\n", "", 1).replace("JSON\n", "", 1)
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end >= start:
            cleaned = cleaned[start : end + 1]
        parsed = json.loads(cleaned)
        if not isinstance(parsed, dict):
            raise ValueError("Expected a JSON object")
        return parsed
