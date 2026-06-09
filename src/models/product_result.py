from dataclasses import dataclass, asdict
from datetime import datetime, timezone
from typing import Any


@dataclass(frozen=True)
class ProductResult:
    product_query: str
    retailer: str
    rank: int
    brand: str | None
    product_name: str | None
    raw_product_title: str | None
    price: str | None
    review_score: float | None
    review_count: str | None
    availability: str | None
    delivery_time: str | None
    source_url: str | None
    crawled_at: str
    raw: dict[str, Any]

    @classmethod
    def create(
        cls,
        *,
        product_query: str,
        retailer: str,
        rank: int = 1,
        brand: str | None = None,
        product_name: str | None = None,
        raw_product_title: str | None = None,
        price: str | None = None,
        review_score: float | None = None,
        review_count: str | None = None,
        availability: str | None = None,
        delivery_time: str | None = None,
        source_url: str | None = None,
        raw: dict[str, Any] | None = None,
    ) -> "ProductResult":
        return cls(
            product_query=product_query,
            retailer=retailer,
            rank=rank,
            brand=brand,
            product_name=product_name,
            raw_product_title=raw_product_title,
            price=price,
            review_score=review_score,
            review_count=review_count,
            availability=availability,
            delivery_time=delivery_time,
            source_url=source_url,
            crawled_at=datetime.now(timezone.utc).isoformat(),
            raw=raw or {},
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
