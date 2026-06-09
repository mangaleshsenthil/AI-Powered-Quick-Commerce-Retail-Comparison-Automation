from src.models.product_result import ProductResult
from src.retailers.base import RetailerAdapter


class StubRetailerAdapter(RetailerAdapter):
    def __init__(self, name: str) -> None:
        super().__init__(name)

    async def fetch_product(self, product_query: str) -> ProductResult:
        return ProductResult.create(
            product_query=product_query,
            retailer=self.name,
            product_name=product_query,
            price=None,
            availability="not_implemented",
            source_url=None,
            raw={"status": "stub", "note": "retailer adapter not implemented yet"},
        )
