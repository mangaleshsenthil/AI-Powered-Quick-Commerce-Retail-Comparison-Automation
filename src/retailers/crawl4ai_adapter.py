from __future__ import annotations

import re
from typing import Any

from src.config.settings import CrawlSettings
from src.models.product_result import ProductResult
from src.retailers.base import RetailerAdapter

try:
    from crawl4ai import AsyncWebCrawler, BrowserConfig, CacheMode, CrawlerRunConfig
except ImportError:  # pragma: no cover
    AsyncWebCrawler = None
    BrowserConfig = None
    CacheMode = None
    CrawlerRunConfig = None


def run_crawler_sync(crawl_url: str, browser_config: Any, run_config: Any) -> Any:
    import asyncio
    import sys
    
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
        
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    async def _do_crawl():
        async with AsyncWebCrawler(config=browser_config) as crawler:
            return await crawler.arun(url=crawl_url, config=run_config)
            
    try:
        return loop.run_until_complete(_do_crawl())
    finally:
        loop.close()



PRICE_PATTERN = re.compile(r"\u20b9\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)")

# Comprehensive review patterns — ordered most-specific first
# Matches: 4.2/5  |  4.2 out of 5  |  4.2 stars  |  ★4.2  |  rated 4.2
_REVIEW_PATTERNS = [
    re.compile(r"(\d+(?:\.\d)?)\s*/\s*5", re.IGNORECASE),
    re.compile(r"(\d+(?:\.\d)?)\s*out\s+of\s+5", re.IGNORECASE),
    re.compile(r"(\d+(?:\.\d)?)\s*(?:stars?|★|⭐)", re.IGNORECASE),
    re.compile(r"(?:★|⭐|rated?|rating)\s*:?\s*(\d+(?:\.\d)?)", re.IGNORECASE),
    # BigBasket/Zepto: standalone decimal (3.0–5.0) near ratings keyword within 40 chars
    re.compile(r"(\d+\.\d)(?=.{0,40}(?:ratings?|reviews?))", re.IGNORECASE | re.DOTALL),
    re.compile(r"(?:ratings?|reviews?)(?:.{0,40}?)(\d+\.\d)", re.IGNORECASE | re.DOTALL),
]
REVIEW_COUNT_PATTERN = re.compile(
    r"(\d[\d,.]*[kKmM]?)\s*(?:ratings?|reviews?|votes?)",
    re.IGNORECASE,
)

DELIVERY_TIME_PATTERN = re.compile(
    r"\b(\d+\s*(?:mins?|minutes?|hrs?|hours?|days?)|today|tomorrow)\b",
    re.IGNORECASE,
)

MARKETING_PREFIXES = (
    "buy ",
    "shop ",
    "order ",
    "get ",
)

MARKETING_MARKERS = (
    " online",
    " best price",
    " at best price",
    " delivered",
    " doorstep",
    " grocery",
    " store",
)

RETAILER_MARKERS = (
    "blinkit",
    "bigbasket",
    "dmart",
    "dmart.in",
    "zepto",
)

TRAILING_STOP_WORDS = {"at", "for", "and", "with", "to"}


def extract_review_score(text: str) -> tuple[float | None, str | None]:
    """
    Extract a numeric review score and count string from a block of text.
    Returns (score_float_or_None, count_str_or_None).
    Tries patterns from most-specific to least-specific; validates 1.0–5.0 range.
    """
    score: float | None = None
    count: str | None = None

    for pattern in _REVIEW_PATTERNS:
        m = pattern.search(text)
        if m:
            # Take first non-None group
            raw = next((g for g in m.groups() if g is not None), None)
            if raw:
                try:
                    val = float(raw)
                    if 1.0 <= val <= 5.0:   # strict range to avoid price false-matches
                        score = val
                        break
                except ValueError:
                    pass

    m2 = REVIEW_COUNT_PATTERN.search(text)
    if m2:
        count = m2.group(0).strip()

    return score, count


def extract_delivery_time(text: str) -> str | None:
    m = DELIVERY_TIME_PATTERN.search(text)
    return m.group(1).lower() if m else None


class Crawl4AIRetailerAdapter(RetailerAdapter):
    def __init__(self, name: str) -> None:
        super().__init__(name)

    async def fetch_all_products(self, product_query: str, pincode: str | None = None) -> list["ProductResult"]:
        """Generic fallback: returns all price-matched items from the page."""
        if AsyncWebCrawler is None or BrowserConfig is None or CacheMode is None or CrawlerRunConfig is None:
            raise RuntimeError("crawl4ai is not installed or could not be imported")

        settings = CrawlSettings()
        browser_config = BrowserConfig(
            browser_type="chromium",
            headless=True,
            viewport_width=1280,
            viewport_height=900,
            text_mode=True,
            light_mode=True,
            avoid_ads=True,
            enable_stealth=True,
            ignore_https_errors=True,
            user_agent=settings.user_agent,
        )

        js_code = None
        if pincode:
            js_code = f"""
            (async () => {{
                try {{
                    const inputs = Array.from(document.querySelectorAll('input'));
                    const pinInput = inputs.find(i => 
                        (i.placeholder && i.placeholder.toLowerCase().includes('pin')) ||
                        (i.name && i.name.toLowerCase().includes('pin')) ||
                        (i.id && i.id.toLowerCase().includes('pin'))
                    );
                    if (pinInput) {{
                        pinInput.focus();
                        pinInput.value = '{pincode}';
                        pinInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
                        pinInput.dispatchEvent(new Event('change', {{ bubbles: true }}));
                        const form = pinInput.closest('form');
                        if (form) {{ form.requestSubmit(); }}
                        else {{
                            pinInput.dispatchEvent(new KeyboardEvent('keydown', {{ key: 'Enter', code: 'Enter', keyCode: 13, bubbles: true }}));
                        }}
                        await new Promise(r => setTimeout(r, 3000));
                    }}
                }} catch (e) {{ console.error(e); }}
            }})();
            """

        run_config = CrawlerRunConfig(
            cache_mode=CacheMode.BYPASS,
            page_timeout=settings.timeout_seconds * 1000,
            word_count_threshold=5,
            remove_overlay_elements=True,
            remove_consent_popups=True,
            scan_full_page=False,
            verbose=False,
            js_code=js_code,
            delay_before_return_html=0.1,
        )

        crawl_url = self.build_search_url(product_query)
        import asyncio
        result = await asyncio.to_thread(
            run_crawler_sync,
            crawl_url,
            browser_config,
            run_config
        )

        if not result.success:
            return [ProductResult.create(
                product_query=product_query,
                retailer=self.name,
                availability="crawl_failed",
                source_url=result.url,
                raw={
                    "crawl_url": crawl_url,
                    "status_code": result.status_code,
                    "error_message": result.error_message,
                },
            )]

        parsed_text = self._combined_text(result)
        raw_payload = {
            "crawl_url": crawl_url,
            "status_code": result.status_code,
            "metadata": result.metadata or {},
            "links_count": {key: len(value) for key, value in (result.links or {}).items()},
        }
        if result.extracted_content:
            raw_payload["extracted_content"] = result.extracted_content

        # Extract all ₹-price occurrences with surrounding context
        products: list[ProductResult] = []
        for rank, price_match in enumerate(PRICE_PATTERN.finditer(parsed_text), start=1):
            price = f"₹{price_match.group(1)}"
            # Grab up to 200 chars before + after the price as context
            start = max(0, price_match.start() - 120)
            context = parsed_text[start:price_match.end() + 100].strip()
            name_candidate = parsed_text[start:price_match.start()].strip().split("\n")[-1].strip(" \t#*-:;|")
            product_name = self._normalize_product_candidate(name_candidate, product_query) if name_candidate else None
            brand = None

            rev_score, rev_count = extract_review_score(context)
            delivery_time = extract_delivery_time(context) or extract_delivery_time(parsed_text[:1500])

            products.append(ProductResult.create(
                product_query=product_query,
                retailer=self.name,
                rank=rank,
                brand=brand,
                product_name=product_name,
                raw_product_title=name_candidate or product_name,
                price=price,
                review_score=rev_score,
                review_count=rev_count,
                availability="available",
                delivery_time=delivery_time,
                source_url=result.url,
                raw=raw_payload,
            ))

        if not products:
            product_name = self._extract_product_name(parsed_text, product_query, result.metadata)
            price = self._extract_price(parsed_text)
            rev_score, rev_count = extract_review_score(parsed_text[:2000])
            delivery_time = extract_delivery_time(parsed_text[:2000])
            products.append(ProductResult.create(
                product_query=product_query,
                retailer=self.name,
                product_name=product_name,
                raw_product_title=product_name,
                price=price,
                review_score=rev_score,
                review_count=rev_count,
                availability="available" if price else "unknown",
                delivery_time=delivery_time,
                source_url=result.url,
                raw=raw_payload,
            ))

        return products

    async def fetch_product(self, product_query: str, pincode: str | None = None) -> ProductResult:
        if AsyncWebCrawler is None or BrowserConfig is None or CacheMode is None or CrawlerRunConfig is None:
            raise RuntimeError("crawl4ai is not installed or could not be imported")

        settings = CrawlSettings()
        browser_config = BrowserConfig(
            browser_type="chromium",
            headless=True,
            viewport_width=1280,
            viewport_height=900,
            text_mode=True,
            light_mode=True,
            avoid_ads=True,
            enable_stealth=True,
            ignore_https_errors=True,
            user_agent=settings.user_agent,
        )

        js_code = None
        if pincode:
            js_code = f"""
            (async () => {{
                try {{
                    const inputs = Array.from(document.querySelectorAll('input'));
                    const pinInput = inputs.find(i => 
                        (i.placeholder && i.placeholder.toLowerCase().includes('pin')) ||
                        (i.name && i.name.toLowerCase().includes('pin')) ||
                        (i.id && i.id.toLowerCase().includes('pin'))
                    );
                    if (pinInput) {{
                        pinInput.focus();
                        pinInput.value = '{pincode}';
                        pinInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
                        pinInput.dispatchEvent(new Event('change', {{ bubbles: true }}));
                        const form = pinInput.closest('form');
                        if (form) {{ form.requestSubmit(); }}
                        else {{
                            pinInput.dispatchEvent(new KeyboardEvent('keydown', {{ key: 'Enter', code: 'Enter', keyCode: 13, bubbles: true }}));
                        }}
                        await new Promise(r => setTimeout(r, 3000));
                    }}
                }} catch (e) {{ console.error(e); }}
            }})();
            """

        run_config = CrawlerRunConfig(
            cache_mode=CacheMode.BYPASS,
            page_timeout=settings.timeout_seconds * 1000,
            word_count_threshold=5,
            remove_overlay_elements=True,
            remove_consent_popups=True,
            scan_full_page=False,
            verbose=False,
            js_code=js_code,
            delay_before_return_html=0.1,
        )

        crawl_url = self.build_search_url(product_query)
        async with AsyncWebCrawler(config=browser_config) as crawler:
            result = await crawler.arun(url=crawl_url, config=run_config)

        if not result.success:
            return ProductResult.create(
                product_query=product_query,
                retailer=self.name,
                product_name=None,
                price=None,
                availability="crawl_failed",
                source_url=result.url,
                raw={
                    "crawl_url": crawl_url,
                    "status_code": result.status_code,
                    "error_message": result.error_message,
                },
            )

        parsed_text = self._combined_text(result)
        product_name = self._extract_product_name(parsed_text, product_query, result.metadata)
        price = self._extract_price(parsed_text)
        availability = "available" if price else "unknown"
        rev_score, rev_count = extract_review_score(parsed_text[:2000])
        delivery_time = extract_delivery_time(parsed_text[:2000])

        raw_payload = {
            "crawl_url": crawl_url,
            "status_code": result.status_code,
            "metadata": result.metadata or {},
            "links_count": {key: len(value) for key, value in (result.links or {}).items()},
        }
        if result.extracted_content:
            raw_payload["extracted_content"] = result.extracted_content

        return ProductResult.create(
            product_query=product_query,
            retailer=self.name,
            product_name=product_name,
            raw_product_title=product_name,
            price=price,
            review_score=rev_score,
            review_count=rev_count,
            availability=availability,
            delivery_time=delivery_time,
            source_url=result.url,
            raw=raw_payload,
        )

    def _combined_text(self, result: Any) -> str:
        parts: list[str] = []

        metadata = getattr(result, "metadata", None)
        if isinstance(metadata, dict):
            parts.extend(str(value) for value in metadata.values() if value)

        markdown = getattr(result, "markdown", None)
        if markdown:
            if hasattr(markdown, "raw_markdown") and markdown.raw_markdown:
                parts.append(markdown.raw_markdown)
            else:
                parts.append(str(markdown))

        cleaned_html = getattr(result, "cleaned_html", None)
        if cleaned_html:
            parts.append(re.sub(r"<[^>]+>", " ", cleaned_html))

        extracted_content = getattr(result, "extracted_content", None)
        if extracted_content:
            parts.append(extracted_content)

        return re.sub(r"\s+", " ", " \n ".join(parts)).strip()

    def _extract_product_name(self, text: str, product_query: str, metadata: dict[str, Any] | None) -> str | None:
        candidates: list[str] = []

        if metadata:
            for key in ("product_name", "name", "title", "og:title", "twitter:title"):
                value = metadata.get(key)
                if isinstance(value, str):
                    cleaned_value = self._normalize_product_candidate(value, product_query)
                    if cleaned_value:
                        candidates.append(cleaned_value)

        candidates.extend(self._candidate_chunks(text))

        best_candidate = self._pick_best_candidate(candidates, product_query)
        if best_candidate:
            return best_candidate

        return None

    def _extract_price(self, text: str) -> str | None:
        match = PRICE_PATTERN.search(text)
        if match:
            return f"\u20b9{match.group(1)}"
        return None

    def _candidate_chunks(self, text: str) -> list[str]:
        chunks: list[str] = []
        for raw_chunk in re.split(r"[\r\n\u2022|]+", text):
            chunk = raw_chunk.strip(" \t#*-:;")
            if 3 <= len(chunk) <= 160:
                chunks.extend(self._candidate_variants(chunk))
        return chunks[:20]

    def _candidate_variants(self, candidate: str) -> list[str]:
        variants: list[str] = []
        cleaned = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", candidate)
        cleaned = re.sub(r"https?://\S+", " ", cleaned)
        cleaned = re.sub(r"\s+", " ", cleaned).strip(" \t#*-:;|")
        lowered = cleaned.lower()
        for marker in (" off ", " add ", " save ", " offer ", " deal "):
            marker_index = lowered.rfind(marker)
            if marker_index > -1:
                tail = cleaned[marker_index + len(marker) :].strip(" \t#*-:;|")
                if tail:
                    variants.append(tail)

        last_currency = cleaned.rfind("₹")
        if last_currency > -1:
            tail = cleaned[last_currency + 1 :].strip(" \t#*-:;|")
            if tail:
                variants.append(tail)

        if cleaned:
            variants.append(cleaned)

        return variants

    def _normalize_product_candidate(self, candidate: str, product_query: str) -> str | None:
        cleaned = re.sub(r"\s+", " ", candidate).strip(" \t#*-:;|")
        if not cleaned:
            return None

        lowered = cleaned.lower()
        query_lower = product_query.lower().strip()

        for prefix in MARKETING_PREFIXES:
            if lowered.startswith(prefix):
                cleaned = cleaned[len(prefix) :].strip(" \t#*-:;|")
                lowered = cleaned.lower()
                break

        for retailer in RETAILER_MARKERS:
            prefix = f"{retailer} "
            if lowered.startswith(prefix):
                cleaned = cleaned[len(prefix) :].strip(" \t#*-:;|")
                lowered = cleaned.lower()
                break

        for marker in MARKETING_MARKERS:
            marker_index = lowered.find(marker)
            if marker_index > 0:
                cleaned = cleaned[:marker_index].strip(" \t#*-:;|")
                lowered = cleaned.lower()
                break

        for separator in (" | ", " - ", " · ", " / "):
            if separator in cleaned:
                left, right = cleaned.split(separator, 1)
                left_score = self._candidate_score(left, query_lower)
                right_score = self._candidate_score(right, query_lower)
                cleaned = left if left_score >= right_score else right
                cleaned = cleaned.strip(" \t#*-:;|")
                lowered = cleaned.lower()
                break

        if lowered.startswith("buy ") and query_lower and query_lower in lowered:
            cleaned = cleaned[4:].strip(" \t#*-:;|")

        words = cleaned.split()
        while words and words[-1].lower() in TRAILING_STOP_WORDS:
            words.pop()
        cleaned = " ".join(words).strip(" \t#*-:;|")

        if cleaned.lower() in RETAILER_MARKERS or cleaned.lower() in {"search", "home"}:
            return None

        return cleaned or None

    def _pick_best_candidate(self, candidates: list[str], product_query: str) -> str | None:
        query_lower = product_query.lower().strip()
        query_tokens = [token for token in re.split(r"\W+", query_lower) if len(token) > 2]

        best_candidate: str | None = None
        best_score = 0.0
        for index, candidate in enumerate(candidates):
            normalized = self._normalize_product_candidate(candidate, product_query)
            if not normalized:
                continue

            score = self._candidate_score(normalized, query_lower, query_tokens) - index * 0.01
            if score > best_score:
                best_score = score
                best_candidate = normalized

        if best_candidate and best_score > 0:
            return best_candidate
        return None

    def _candidate_score(
        self,
        candidate: str,
        query_lower: str,
        query_tokens: list[str] | None = None,
    ) -> float:
        lowered = candidate.lower().strip()
        if not lowered:
            return 0.0

        if lowered == query_lower:
            return 100.0

        score = 0.0
        if query_lower and query_lower in lowered:
            score += 60.0

        if query_tokens is None:
            query_tokens = [token for token in re.split(r"\W+", query_lower) if len(token) > 2]

        overlap = sum(1 for token in query_tokens if token in lowered)
        if overlap == 0 and query_lower not in lowered:
            return 0.0
        score += overlap * 12.0

        candidate_tokens = [token for token in re.split(r"\W+", lowered) if token]
        if candidate_tokens and query_tokens:
            score += max(0.0, 12.0 - abs(len(candidate_tokens) - len(query_tokens)) * 2.0)

        if any(marker in lowered for marker in MARKETING_MARKERS):
            score -= 20.0

        if lowered.startswith("buy "):
            score -= 10.0

        if len(lowered) < 3:
            score = 0.0

        return score
