from __future__ import annotations

import re
from urllib.parse import quote_plus

from src.config.settings import CrawlSettings
from src.models.product_result import ProductResult
from src.retailers.blinkit import BlinkitAdapter  # reuse helpers

try:
    from crawl4ai import AsyncWebCrawler, BrowserConfig, CacheMode, CrawlerRunConfig
except ImportError:
    AsyncWebCrawler = BrowserConfig = CacheMode = CrawlerRunConfig = None

DMART_CATEGORY_URLS: dict[str, list[str]] = {
    "atta":    ["https://www.dmart.in/category/atta-aesc-attasc2"],
    "flour":   ["https://www.dmart.in/category/atta-aesc-attasc2"],
    "wheat":   ["https://www.dmart.in/category/atta-aesc-attasc2"],
    "rice":    ["https://www.dmart.in/category/rice---rice-products-aesc-riceandriceproducts4"],
    "basmati": ["https://www.dmart.in/category/rice---rice-products-aesc-riceandriceproducts4"],
    "dal":     ["https://www.dmart.in/category/dals-aesc-dals"],
    "toor":    ["https://www.dmart.in/category/dals-aesc-dals"],
    "palm":    ["https://www.dmart.in/category/cooking-oil-aesc-cookingoil"],
    "oil":     ["https://www.dmart.in/category/cooking-oil-aesc-cookingoil"],
    "ghee":    ["https://www.dmart.in/category/ghee---vanaspati-aesc-gheeandvanaspati"],
    "sugar":   ["https://www.dmart.in/category/salt---sugar---jaggery-aesc-saltsugarjaggery4"],
    "jaggery": ["https://www.dmart.in/category/salt---sugar---jaggery-aesc-saltsugarjaggery4"],
    "shampoo": ["https://www.dmart.in/category/shampoo-aesc-shampoo"],
    "soap":    ["https://www.dmart.in/category/soap-aesc-soap"],
}

DMART_QUERY_ALIASES: dict[str, str] = {
    "suger": "sugar",
}

_DMART_PROD_RE = re.compile(r'/product/')


class DMartAdapter(BlinkitAdapter):

    def __init__(self) -> None:
        from src.retailers.crawl4ai_adapter import Crawl4AIRetailerAdapter
        Crawl4AIRetailerAdapter.__init__(self, "DMart")

    def _candidate_search_urls(self, product_query: str) -> list[str]:
        raw_query = product_query.strip()
        canonical_query = DMART_QUERY_ALIASES.get(raw_query.lower(), raw_query)
        search_queries = list(dict.fromkeys([raw_query, canonical_query]))
        search_urls = [
            f"https://www.dmart.in/search?query={quote_plus(query)}"
            for query in search_queries
            if query
        ]
        lowered = canonical_query.lower()
        for marker, urls in DMART_CATEGORY_URLS.items():
            if marker in lowered:
                return search_urls + urls
        return search_urls

    async def fetch_all_products(self, product_query: str, pincode: str | None = None) -> list[ProductResult]:
        if AsyncWebCrawler is None:
            raise RuntimeError("crawl4ai is not installed or could not be imported")

        settings = CrawlSettings()
        browser_config = BrowserConfig(
            browser_type="chromium",
            headless=True,
            viewport_width=1365,
            viewport_height=900,
            text_mode=False,
            light_mode=True,
            avoid_ads=True,
            enable_stealth=True,
            ignore_https_errors=True,
            user_agent=settings.user_agent,
        )
        run_config = CrawlerRunConfig(
            cache_mode=CacheMode.BYPASS,
            page_timeout=settings.timeout_seconds * 1000,
            word_count_threshold=3,
            wait_until="networkidle",
            remove_overlay_elements=True,
            remove_consent_popups=True,
            scan_full_page=True,
            max_scroll_steps=6,
            scroll_delay=0.5,
            verbose=False,
        )

        import asyncio
        from src.retailers.crawl4ai_adapter import run_crawler_sync

        for crawl_url in self._candidate_search_urls(product_query):
            result = await asyncio.to_thread(
                run_crawler_sync,
                crawl_url,
                browser_config,
                run_config
            )
            if not result.success:
                continue

            url_map = self._build_url_map(result, "www.dmart.in", _DMART_PROD_RE)
            text = self._get_markdown(result)
            products = self._text_extract(text, product_query, url_map, crawl_url)
            if products:
                raw = {"crawl_url": crawl_url, "status_code": result.status_code}
                return [
                    ProductResult.create(
                        product_query=product_query, retailer=self.name,
                        rank=rank, brand=brand, product_name=name,
                        raw_product_title=name, price=price,
                        review_score=rev, review_count=rcount,
                        availability="available" if price else "unknown",
                        delivery_time=delivery_time,
                        source_url=url, raw=raw,
                    )
                    for rank, (brand, name, price, rev, rcount, delivery_time, url) in enumerate(products, 1)
                ]

        return [ProductResult.create(
            product_query=product_query, retailer=self.name, availability="crawl_failed",
            raw={"error": "no products found"},
        )]
