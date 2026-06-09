from abc import ABC, abstractmethod
from urllib.parse import quote_plus

from src.models.product_result import ProductResult
from src.config.retailers import RETAILER_TARGETS, RetailerTarget


class RetailerAdapter(ABC):
    name: str

    def __init__(self, name: str) -> None:
        self.name = name

    @property
    def target(self) -> RetailerTarget:
        target = RETAILER_TARGETS.get(self.name)
        if target is None:
            raise ValueError(f"Unsupported retailer: {self.name}")
        return target

    def build_search_url(self, product_query: str) -> str:
        target = self.target
        if target.search_url_template:
            return target.search_url_template.format(query=quote_plus(product_query))
        return target.search_url

    @abstractmethod
    async def fetch_all_products(self, product_query: str, pincode: str | None = None) -> list[ProductResult]:
        """Return ALL product variants found on the search page."""
        raise NotImplementedError

    async def fetch_product(self, product_query: str, pincode: str | None = None) -> ProductResult:
        """Return the top (rank=1) result. Kept for backward compatibility."""
        results = await self.fetch_all_products(product_query, pincode)
        if results:
            return results[0]
        return ProductResult.create(
            product_query=product_query,
            retailer=self.name,
            availability="crawl_failed",
            raw={"error_message": "No results returned"},
        )
