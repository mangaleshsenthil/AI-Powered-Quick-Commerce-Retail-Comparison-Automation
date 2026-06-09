from __future__ import annotations

import asyncio
from collections.abc import Iterable

from src.models.product_result import ProductResult
from src.retailers.registry import build_adapter
from src.storage.sqlite_store import SqliteStore


class CrawlerService:
    def __init__(self, retailers: Iterable[str], max_concurrency: int = 3) -> None:
        self.retailers = list(retailers)
        self.max_concurrency = max_concurrency
        self.raw_store = SqliteStore()

    async def crawl(self, product_query: str, quantity: str | None = None, pincode: str | None = None) -> list[ProductResult]:
        effective_query = f"{product_query} {quantity}".strip() if quantity else product_query
        semaphore = asyncio.Semaphore(self.max_concurrency)
        tasks = [self._crawl_one(retailer, effective_query, semaphore, pincode) for retailer in self.retailers]
        results = await asyncio.gather(*tasks)
        
        flattened_results = []
        for sublist in results:
            flattened_results.extend(sublist)
            
        self.raw_store.write(flattened_results)
        return flattened_results

    async def _crawl_one(self, retailer: str, query: str, semaphore: asyncio.Semaphore, pincode: str | None = None) -> list[ProductResult]:
        max_retries = 3
        for attempt in range(max_retries):
            async with semaphore:
                try:
                    adapter = build_adapter(retailer)
                    results = await adapter.fetch_all_products(query, pincode=pincode)
                    
                    # Consider it failed if there are no results or it explicitly returned an error/unknown state
                    is_failed = False
                    if not results:
                        is_failed = True
                    elif len(results) == 1 and results[0].availability in ("crawl_error", "crawl_failed"):
                        is_failed = True
                    elif len(results) == 1 and results[0].availability == "unknown" and not results[0].price:
                        is_failed = True
                        
                    if not is_failed or attempt == max_retries - 1:
                        return results
                        
                except Exception as exc:
                    if attempt == max_retries - 1:
                        return [ProductResult.create(
                            product_query=query,
                            retailer=retailer,
                            product_name=None,
                            price=None,
                            availability="crawl_error",
                            source_url=None,
                            raw={"error_message": str(exc)},
                        )]
            
            # If we reached here, it failed and it's not the last attempt. Wait briefly and retry.
            import asyncio
            await asyncio.sleep(2)
