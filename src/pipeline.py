import asyncio
from typing import Iterable

from src.config.settings import CrawlSettings, DEFAULT_PRODUCTS, DEFAULT_RETAILERS
from src.models.product_result import ProductResult
from src.retailers.registry import build_adapter
from src.storage.sqlite_store import SqliteStore


class CrawlPipeline:
    def __init__(self, retailers: Iterable[str] | None = None, products: Iterable[str] | None = None) -> None:
        settings = CrawlSettings()
        self.retailers = list(retailers or DEFAULT_RETAILERS)
        self.products = list(products or DEFAULT_PRODUCTS)
        self.max_concurrency = settings.max_concurrency
        self.store = SqliteStore()

    async def run(self) -> list[ProductResult]:
        semaphore = asyncio.Semaphore(self.max_concurrency)
        tasks = [
            self._crawl_one(retailer_name, product_query, semaphore)
            for retailer_name in self.retailers
            for product_query in self.products
        ]
        results = await asyncio.gather(*tasks)
        self.store.write(results)
        return results

    async def _crawl_one(self, retailer_name: str, product_query: str, semaphore: asyncio.Semaphore) -> ProductResult:
        async with semaphore:
            try:
                adapter = build_adapter(retailer_name)
                return await adapter.fetch_product(product_query)
            except Exception as exc:
                return ProductResult.create(
                    product_query=product_query,
                    retailer=retailer_name,
                    product_name=None,
                    price=None,
                    availability="crawl_error",
                    source_url=None,
                    raw={"error_message": str(exc)},
                )


async def run_pipeline() -> list[ProductResult]:
    pipeline = CrawlPipeline()
    return await pipeline.run()


def run_pipeline_sync() -> list[ProductResult]:
    return asyncio.run(run_pipeline())
