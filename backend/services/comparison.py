from __future__ import annotations

import asyncio
import json
import re
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.database.models import ChatTurn, ProductSnapshot
from backend.llm.ollama import OllamaClient
from backend.prompts.templates import BRAND_EXTRACTION_PROMPT, CHAT_PROMPT, COMPARISON_PROMPT
from src.models.product_result import ProductResult


class ComparisonService:
    def __init__(self, db: Session, llm: OllamaClient) -> None:
        self.db = db
        self.llm = llm

    async def store_processed(
        self,
        results: list[ProductResult],
        *,
        product: str,
        quantity: str | None,
    ) -> list[ProductSnapshot]:
        valid_results = []
        for result in results:
            raw_title = result.product_name
            if raw_title and re.search(r'\.(jpeg|jpg|png|webp|gif|svg)$', raw_title, re.IGNORECASE):
                continue
            
            clean_price = self._clean_price(result.price)
            num_price = self._numeric_price(clean_price)
            if not clean_price or num_price <= 1.0:
                continue
                
            valid_results.append(result)

        extraction_tasks = [
            self._extract_fields(r.product_name, r.raw, product, quantity)
            for r in valid_results
        ]
        
        extracted_data_list = await asyncio.gather(*extraction_tasks)

        snapshots: list[ProductSnapshot] = []
        for result, extracted in zip(valid_results, extracted_data_list):
            snapshot = ProductSnapshot(
                retailer=result.retailer,
                raw_title=result.product_name,
                brand=extracted.get("brand"),
                product=extracted.get("product") or product,
                quantity=extracted.get("quantity") or quantity,
                availability=result.availability,
                price=self._clean_price(result.price),
                delivery_time=result.delivery_time,
                review=extracted.get("review"),
                rating=self._rating(extracted.get("rating")),
                url=result.source_url,
                raw_json=json.dumps(result.to_dict(), ensure_ascii=False),
            )
            self.db.add(snapshot)
            snapshots.append(snapshot)
            
        self.db.commit()
        for snapshot in snapshots:
            self.db.refresh(snapshot)
        return snapshots

    async def compare(
        self,
        snapshots: list[ProductSnapshot],
        *,
        product: str,
        quantity: str | None,
    ) -> dict[str, Any]:
        products_json = json.dumps([self.to_public_dict(item) for item in snapshots], ensure_ascii=False)
        fallback = self._comparison_fallback(snapshots, quantity)
        prompt = COMPARISON_PROMPT.format(product=product, quantity=quantity or "not specified", products_json=products_json)
        return await self.llm.generate_json(prompt, fallback=fallback)

    async def chat(self, *, session_id: str, message: str) -> str:
        turns = self.db.scalars(select(ChatTurn).where(ChatTurn.session_id == session_id).order_by(ChatTurn.created_at)).all()
        product = self._session_value(turns, "product") or "current product"
        quantity = self._session_value(turns, "quantity")
        recommendations = self._session_value(turns, "recommendations") or {}
        products = self._session_products(session_id)
        history_json = json.dumps([{"role": turn.role, "content": turn.content} for turn in turns[-10:]], ensure_ascii=False)
        products_json = json.dumps([self.to_public_dict(item) for item in products], ensure_ascii=False)
        recommendations_json = json.dumps(recommendations, ensure_ascii=False)
        prompt = CHAT_PROMPT.format(
            product=product,
            quantity=quantity or "not specified",
            products_json=products_json,
            recommendations_json=recommendations_json,
            history_json=history_json,
            message=message,
        )
        try:
            answer = await self.llm.generate(prompt, temperature=0.2)
        except Exception:
            answer = self._chat_fallback(message, products)

        self.db.add(ChatTurn(session_id=session_id, role="user", content=message))
        self.db.add(ChatTurn(session_id=session_id, role="assistant", content=answer))
        self.db.commit()
        return answer

    def start_session(self, *, product: str, quantity: str | None, product_ids: list[int], summary: str, recommendations: dict[str, Any] | None = None) -> str:
        session_id = uuid.uuid4().hex
        context = json.dumps(
            {"product": product, "quantity": quantity, "product_ids": product_ids, "summary": summary, "recommendations": recommendations or {}},
            ensure_ascii=False,
        )
        self.db.add(ChatTurn(session_id=session_id, role="system", content=context))
        self.db.commit()
        return session_id

    async def _extract_fields(
        self,
        raw_title: str | None,
        raw_payload: dict[str, Any],
        product: str,
        quantity: str | None,
    ) -> dict[str, Any]:
        fallback = {
            "brand": self._guess_brand(raw_title),
            "product": product,
            "quantity": self._guess_quantity(raw_title) or quantity,
            "rating": None,
            "review": None,
        }
        prompt = BRAND_EXTRACTION_PROMPT.format(
            product=product,
            quantity=quantity or "not specified",
            raw_title=raw_title or "",
            raw_payload=json.dumps(raw_payload, ensure_ascii=False)[:2500],
        )
        return await self.llm.generate_json(prompt, fallback=fallback)

    def to_public_dict(self, item: ProductSnapshot) -> dict[str, Any]:
        try:
            raw = json.loads(item.raw_json or "{}")
        except json.JSONDecodeError:
            raw = {}
        return {
            "id": item.id,
            "retailer": item.retailer,
            "raw_title": item.raw_title,
            "brand": item.brand,
            "product": item.product,
            "quantity": item.quantity,
            "availability": item.availability,
            "price": item.price,
            "delivery_time": item.delivery_time,
            "review": item.review,
            "rating": item.rating,
            "url": item.url,
            "timestamp": item.timestamp.isoformat() if hasattr(item.timestamp, "isoformat") else item.timestamp,
            "raw": raw,
        }

    def _comparison_fallback(self, snapshots: list[ProductSnapshot], quantity: str | None = None) -> dict[str, Any]:
        available = [item for item in snapshots if item.price]
        
        exact_match = available
        if quantity:
            q_lower = quantity.lower().replace(" ", "")
            matched = [
                item for item in available 
                if (item.quantity and q_lower in item.quantity.lower().replace(" ", ""))
                or (item.raw_title and q_lower in item.raw_title.lower().replace(" ", ""))
            ]
            if matched:
                exact_match = matched

        cheapest_exact = min(exact_match, key=lambda item: self._numeric_price(item.price), default=None)
        cheapest_overall = min(available, key=lambda item: self._numeric_price(item.price), default=None)
        highest_exact = max([item for item in exact_match if item.rating is not None], key=lambda item: item.rating or 0, default=None)
        overall = exact_match[0] if exact_match else (snapshots[0] if snapshots else None)

        def parse_minutes(dtime: str | None) -> float:
            if not dtime:
                return float('inf')
            m = re.search(r'(\d+)', dtime)
            if m:
                val = float(m.group(1))
                if 'hr' in dtime.lower() or 'hour' in dtime.lower():
                    val *= 60
                elif 'day' in dtime.lower():
                    val *= 1440
                return val
            if 'today' in dtime.lower():
                return 1440
            if 'tomorrow' in dtime.lower():
                return 2880
            return float('inf')

        soon_arrival = None
        if exact_match:
            valid_delivery = [item for item in exact_match if item.delivery_time]
            if valid_delivery:
                soon_arrival = min(valid_delivery, key=lambda item: (parse_minutes(item.delivery_time), -1 * (item.rating or 0), self._numeric_price(item.price)), default=None)

        def rec(item: ProductSnapshot | None, title: str, extra_reason: str = "") -> dict[str, Any]:
            if item is None:
                return {"product_id": None, "title": title, "reason": "No matching crawled product was available."}
            reason = f"Selected from {item.retailer} with price {item.price or 'not listed'} and availability {item.availability or 'unknown'}."
            if extra_reason:
                reason += f" {extra_reason}"
            return {
                "product_id": item.id,
                "title": item.raw_title or f"{item.brand or 'Product'} at {item.retailer}",
                "reason": reason,
            }

        recs = {
            "best_overall": rec(overall, "Best overall", f"Matches requested quantity: {quantity}." if quantity else ""),
            "best_budget": rec(cheapest_exact, "Best budget option", "Cheapest option for your requested quantity."),
            "highest_rated": rec(highest_exact or overall, "Highest rated"),
            "premium": rec(highest_exact or overall, "Premium recommendation"),
        }
        if soon_arrival:
            recs["soon_arrival"] = rec(soon_arrival, "Soon arrival", "Fastest delivery time with good quality.")

        if cheapest_overall and cheapest_exact and cheapest_overall.id != cheapest_exact.id:
            recs["best_value"] = rec(cheapest_overall, "Best value alternative", "Different quantity, but lowest overall price.")
        else:
            recs["best_value"] = rec(cheapest_exact or overall, "Best value", "Great price for the requested quantity.")

        return {
            "summary": "Products were crawled and compared using basic logic. Start Ollama for richer AI reasoning.",
            "recommendations": recs,
        }

    def _chat_fallback(self, message: str, products: list[ProductSnapshot]) -> str:
        lowered = message.lower()
        filtered = products
        if "stock" in lowered or "available" in lowered:
            filtered = [item for item in products if item.availability == "available"]
        if "premium" in lowered:
            filtered = [item for item in products if item.rating and item.rating >= 4.2] or products
        if not filtered:
            return "I do not have matching products in the current context."
        lines = [f"{item.retailer}: {item.raw_title or item.product} at {item.price or 'price unavailable'}" for item in filtered[:5]]
        return "Using the current extracted data: " + "; ".join(lines)

    def _session_value(self, turns: list[ChatTurn], key: str) -> Any | None:
        for turn in turns:
            if turn.role != "system":
                continue
            try:
                value = json.loads(turn.content).get(key)
                if value is not None:
                    return value
            except json.JSONDecodeError:
                pass
        return None

    def _session_products(self, session_id: str) -> list[ProductSnapshot]:
        system_turn = self.db.scalars(select(ChatTurn).where(ChatTurn.session_id == session_id, ChatTurn.role == "system")).first()
        if not system_turn:
            return []
        try:
            product_ids = json.loads(system_turn.content).get("product_ids", [])
        except json.JSONDecodeError:
            product_ids = []
        if not product_ids:
            return []
        return list(self.db.scalars(select(ProductSnapshot).where(ProductSnapshot.id.in_(product_ids))).all())

    def _guess_brand(self, raw_title: str | None) -> str | None:
        if not raw_title:
            return None
        first = raw_title.split()[0].strip(",-")
        return first or None

    def _guess_quantity(self, raw_title: str | None) -> str | None:
        if not raw_title:
            return None
        match = re.search(r"(\d+(?:\.\d+)?)\s?(kg|g|gm|ml|l|litre|liter|pcs|pc)", raw_title, re.I)
        return match.group(0) if match else None

    def _clean_price(self, price: str | None) -> str | None:
        if not price:
            return None
        return price.replace("â‚¹", "₹").strip()

    def _numeric_price(self, price: str | None) -> float:
        if not price:
            return float("inf")
        match = re.search(r"([0-9][0-9,]*(?:\.[0-9]+)?)", price)
        return float(match.group(1).replace(",", "")) if match else float("inf")

    def _rating(self, value: Any) -> float | None:
        try:
            return float(value) if value is not None else None
        except (TypeError, ValueError):
            return None
