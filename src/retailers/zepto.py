from __future__ import annotations

import re
from urllib.parse import quote_plus

from src.config.settings import CrawlSettings
from src.models.product_result import ProductResult
from src.retailers.blinkit import BlinkitAdapter

try:
    from crawl4ai import AsyncWebCrawler, BrowserConfig, CacheMode, CrawlerRunConfig
except ImportError:
    AsyncWebCrawler = BrowserConfig = CacheMode = CrawlerRunConfig = None

_ZEPTO_PROD_RE = re.compile(r'/pn/|/pvid/')


class ZeptoAdapter(BlinkitAdapter):

    def __init__(self) -> None:
        from src.retailers.crawl4ai_adapter import Crawl4AIRetailerAdapter
        Crawl4AIRetailerAdapter.__init__(self, "Zepto")

    def _candidate_search_urls(self, product_query: str) -> list[str]:
        encoded = quote_plus(product_query.strip())
        lowered = product_query.lower()
        urls = [f"https://www.zepto.com/search?query={encoded}"]
        if any(m in lowered for m in ("atta", "flour", "wheat")):
            urls.append("https://www.zepto.com/search?query=Atta")
        elif any(m in lowered for m in ("toor", "dal")):
            urls.append("https://www.zepto.com/search?query=Toor+Dal")
        elif any(m in lowered for m in ("rice", "basmati")):
            urls.append("https://www.zepto.com/search?query=Basmati+Rice")
        elif "sugar" in lowered:
            urls.append("https://www.zepto.com/search?query=Sugar")
        elif "oil" in lowered or "palm" in lowered:
            urls.append("https://www.zepto.com/search?query=Palm+Oil")
        return urls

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
            max_scroll_steps=5,
            scroll_delay=0.4,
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

            url_map = self._build_url_map(result, "www.zepto.com", _ZEPTO_PROD_RE)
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
