from __future__ import annotations

from backend.llm.ollama import OllamaClient
from backend.prompts.templates import PRODUCT_VERIFICATION_PROMPT


QUANTITY_KEYWORDS = {
    "rice",
    "sugar",
    "wheat",
    "flour",
    "atta",
    "dal",
    "lentil",
    "vegetable",
    "fruit",
    "oil",
    "milk",
    "ghee",
    "salt",
    "jaggery",
}
NON_PRODUCT_WORDS = {"hello", "weather", "news", "joke", "recipe", "time"}


class VerificationService:
    def __init__(self, llm: OllamaClient) -> None:
        self.llm = llm

    async def verify(self, query: str) -> dict:
        fallback = self._fallback(query)
        prompt = PRODUCT_VERIFICATION_PROMPT.format(query=query)
        data = await self.llm.generate_json(prompt, fallback=fallback)
        return {
            "is_product": bool(data.get("is_product", fallback["is_product"])),
            "requires_quantity": bool(data.get("requires_quantity", fallback["requires_quantity"])),
            "normalized_product": data.get("normalized_product") or fallback["normalized_product"],
            "reason": data.get("reason") or fallback["reason"],
        }

    def _fallback(self, query: str) -> dict:
        normalized = " ".join(query.strip().split())
        lowered = normalized.lower()
        is_product = bool(normalized) and lowered not in NON_PRODUCT_WORDS
        requires_quantity = any(keyword in lowered for keyword in QUANTITY_KEYWORDS)
        return {
            "is_product": is_product,
            "requires_quantity": requires_quantity,
            "normalized_product": normalized.title() if normalized else None,
            "reason": "Heuristic validation used because the local LLM was unavailable.",
        }
