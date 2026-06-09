from __future__ import annotations

import html
import re
from typing import Any
from urllib.parse import quote_plus

from src.config.settings import CrawlSettings
from src.models.product_result import ProductResult
from src.retailers.crawl4ai_adapter import (
    Crawl4AIRetailerAdapter,
    PRICE_PATTERN,
    extract_review_score,
    extract_delivery_time,
)

try:
    from crawl4ai import AsyncWebCrawler, BrowserConfig, CacheMode, CrawlerRunConfig
except ImportError:
    AsyncWebCrawler = BrowserConfig = CacheMode = CrawlerRunConfig = None

_BRAND_RE = re.compile(r'^([A-Z][A-Za-z&\'\-\.]+(?:\s+[A-Z][A-Za-z&\'\-\.]+)*)')
_GENERIC = {"palm","refined","pure","natural","organic","premium","fresh","classic","special","regular","raw"}

def _guess_brand(name: str) -> str | None:
    head = re.split(r'[,\-]|\s+\d', name)[0].strip()
    m = _BRAND_RE.match(head)
    if m:
        c = m.group(1).strip()
        return None if len(c.split()) == 1 and c.lower() in _GENERIC else (c or None)
    return None

_RELATED_TERMS = {
    "sugar": {"sugar", "jaggery", "sakkare", "misri", "khand", "boora", "cheeni", "bella", "bellam"},
    "jaggery": {"jaggery", "sugar", "gud", "bella", "bellam", "misri"},
    "atta": {"atta", "wheat", "flour", "maida", "sooji", "besan"},
    "flour": {"atta", "wheat", "flour", "maida", "sooji", "besan"},
    "wheat": {"atta", "wheat", "flour"},
    "rice": {"rice", "basmati", "sona", "masoori", "chawal", "poha", "murmura"},
    "dal": {"dal", "toor", "moong", "urad", "masoor", "chana", "lentil", "rajma", "chhole"},
    "oil": {"oil", "sunflower", "mustard", "groundnut", "palm", "coconut", "blend", "tel"},
    "ghee": {"ghee", "vanaspati", "cow"},
    "salt": {"salt", "namak", "uppu", "sendha"},
}

def _is_valid_product(title: str, query: str) -> bool:
    lower_title = title.lower()
    lower_query = query.lower().strip()
    
    # Fast path: exact match of query word
    if lower_query in lower_title:
        return True
        
    query_words = [w for w in re.split(r"\W+", lower_query) if len(w) >= 3]
    if not query_words:
        return True # Fallback for very short queries
        
    allowed_terms = set(query_words)
    for qw in query_words:
        for key, terms in _RELATED_TERMS.items():
            if qw == key or qw in terms:
                allowed_terms.update(terms)
                
    for term in allowed_terms:
        if term in lower_title:
            return True
            
    return False

# Blinkit product link pattern
_BLINKIT_PROD_RE = re.compile(r'/prn/|/pn/|/cn/')


class BlinkitAdapter(Crawl4AIRetailerAdapter):

    def __init__(self) -> None:
        super().__init__("Blinkit")

    def _candidate_search_urls(self, product_query: str) -> list[str]:
        encoded = quote_plus(product_query.strip())
        return [
            f"https://blinkit.com/s/?q={encoded}",
            f"https://blinkit.com/search?q={encoded}",
        ]

    async def fetch_all_products(self, product_query: str, pincode: str | None = None) -> list[ProductResult]:
        if AsyncWebCrawler is None:
            raise RuntimeError("crawl4ai is not installed or could not be imported")

        settings = CrawlSettings()
        browser_config = BrowserConfig(
            browser_type="chromium",
            headless=True,
            viewport_width=1365,
            viewport_height=900,
            text_mode=False,          # ← must be False for JS-rendered product cards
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
            word_count_threshold=3,
            wait_until="networkidle",
            remove_overlay_elements=True,
            remove_consent_popups=True,
            scan_full_page=True,
            max_scroll_steps=5,
            scroll_delay=0.4,
            verbose=False,
            js_code=js_code,
            delay_before_return_html=0.1,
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

            # Build product-URL lookup from crawl4ai's link extraction
            product_url_map = self._build_url_map(result, "blinkit.com", _BLINKIT_PROD_RE)

            text = self._get_markdown(result)
            products = self._text_extract(text, product_query, product_url_map, crawl_url)
            if products:
                raw = {"crawl_url": crawl_url, "status_code": result.status_code}
                return [
                    ProductResult.create(
                        product_query=product_query, retailer=self.name,
                        rank=rank, brand=brand, product_name=name,
                        raw_product_title=name, price=price,
                        review_score=rev, review_count=rcount,
                        availability="available" if price else "unknown",
                        delivery_time=dtime,
                        source_url=url, raw=raw,
                    )
                    for rank, (brand, name, price, rev, rcount, dtime, url) in enumerate(products, 1)
                ]

        return [ProductResult.create(
            product_query=product_query, retailer=self.name, availability="crawl_failed",
            raw={"error": "no products found"},
        )]

    # ── shared helpers ────────────────────────────────────────────────────────

    def _get_markdown(self, result: Any) -> str:
        md = getattr(result, "markdown", None)
        if md:
            return md.raw_markdown if hasattr(md, "raw_markdown") and md.raw_markdown else str(md)
        ch = getattr(result, "cleaned_html", "") or ""
        return re.sub(r"<[^>]+>", " ", ch) if ch else ""

    def _build_url_map(self, result: Any, domain: str, pattern: re.Pattern) -> dict[str, str]:
        """Map link-text → absolute URL for internal product links."""
        links = (result.links or {}).get("internal", [])
        url_map: dict[str, str] = {}
        for lnk in links:
            href = lnk.get("href", "")
            if not pattern.search(href):
                continue
            text = lnk.get("text", "").strip()
            if not text:
                continue
            full = href if href.startswith("http") else f"https://{domain}{href}"
            url_map[text.lower()] = full
        return url_map

    def _find_url(self, name: str, url_map: dict[str, str]) -> str | None:
        """Match a product name to its individual product URL."""
        if not url_map:
            return None
        name_lower = name.lower()
        # Exact match first
        if name_lower in url_map:
            return url_map[name_lower]
        # Token overlap
        name_tokens = set(re.split(r'\W+', name_lower)) - {'', 'the', 'a', 'an', 'of', 'for', 'with'}
        best, best_score = None, 1
        for key, url in url_map.items():
            key_tokens = set(re.split(r'\W+', key)) - {'', 'the', 'a', 'an'}
            score = len(name_tokens & key_tokens)
            if score > best_score:
                best_score, best = score, url
        return best

    def _text_extract(
        self, text: str, product_query: str,
        url_map: dict[str, str], page_url: str,
    ) -> list[tuple]:
        """Extract products from markdown text. Uses link-based parsing for BB, DMart, Zepto, and price-anchor walk for Blinkit."""
        results: list[tuple] = []
        seen_urls: set[str] = set()

        # Strip markdown escape sequences (e.g. \[ \] \* produced by crawl4ai)
        # Only remove backslash-escapes before punctuation, not all backslashes
        text = re.sub(r'\\([^\w\s])', r'\1', text)

        # Price pattern: ₹ is standard; ? matches only as a word-start to avoid
        # false positives from URL query strings like "?q=123" or "?page=2"
        price_pat = re.compile(r"(?:₹|(?<![\w=/&])\?)\s*([\d,]+(?:\.\d{1,2})?)")
        nested_link_re = re.compile(r'\[\s*!\[([^\]]*)\]\(([^)]+)\)(.*?)\]\((https?://[^\s)]+)\)', re.DOTALL)
        std_link_re = re.compile(r'\[([^\]\n]+)\]\((https?://[^\s)]+)\)')

        # Get lowercase query words of length >= 3 for typo-resilient validation
        query_words = [w for w in re.split(r"\W+", product_query.lower()) if len(w) >= 3]

        print(f"DEBUG {self.name}: text len={len(text)}, price_pat matches={len(list(price_pat.finditer(text)))}")

        if self.name in ("BigBasket", "DMart", "Zepto"):
            # 1. Nested links (like Zepto)
            for m in nested_link_re.finditer(text):
                title = m.group(1).strip()
                img_url = m.group(2)
                internal_text = m.group(3)
                prod_url = m.group(4).strip()
                
                # Check if it is a product link
                is_prod = False
                if self.name == "Zepto" and ("/pn/" in prod_url or "/pvid/" in prod_url):
                    is_prod = True
                elif self.name == "BigBasket" and ("/pd/" in prod_url or "/p/" in prod_url):
                    is_prod = True
                elif self.name == "DMart" and "/product/" in prod_url:
                    is_prod = True
                    
                if not is_prod or prod_url in seen_urls:
                    continue
                seen_urls.add(prod_url)
                
                # Build context for price/reviews
                match_end = m.end()
                context = internal_text + "\n" + text[match_end : match_end + 300]
                
                # Extract minimum price
                prices = []
                for pm in price_pat.finditer(context):
                    end = pm.end()
                    post_str = context[end : end + 30].lower().strip()
                    words = post_str.split()
                    first_word = words[0] if words else ""
                    second_word = words[1] if len(words) > 1 else ""
                    
                    if (first_word.startswith("/") or 
                        "1kg" in first_word or "1g" in first_word or "1l" in first_word or
                        first_word == "off" or (first_word == "%" and second_word == "off") or
                        "off" in first_word or "off" in first_word.replace("?", "")):
                        continue
                    try:
                        prices.append(float(pm.group(1).replace(",", "")))
                    except ValueError:
                        pass
                price_str = f"₹{min(prices):.2f}" if prices else None
                
                # Extract reviews and delivery time
                rev, rcount = extract_review_score(context)
                dtime = extract_delivery_time(context)
                brand = _guess_brand(title)
                if _is_valid_product(title, product_query):
                    results.append((brand, title, price_str, rev, rcount, dtime, prod_url))
                
            # 2. Standard links (like BigBasket, DMart)
            for m in std_link_re.finditer(text):
                title = m.group(1).strip()
                prod_url = m.group(2).strip()
                
                # Skip if already processed or is an image description
                if prod_url in seen_urls or title.startswith("!"):
                    continue
                    
                # Check if it is a product link
                is_prod = False
                if self.name == "Zepto" and ("/pn/" in prod_url or "/pvid/" in prod_url):
                    is_prod = True
                elif self.name == "BigBasket" and ("/pd/" in prod_url or "/p/" in prod_url):
                    is_prod = True
                elif self.name == "DMart" and "/product/" in prod_url:
                    is_prod = True
                    
                if not is_prod:
                    continue
                seen_urls.add(prod_url)
                
                # Build context for price/reviews
                match_end = m.end()
                context = text[match_end : match_end + 300]
                
                # Extract minimum price
                prices = []
                for pm in price_pat.finditer(context):
                    end = pm.end()
                    post_str = context[end : end + 30].lower().strip()
                    words = post_str.split()
                    first_word = words[0] if words else ""
                    second_word = words[1] if len(words) > 1 else ""
                    
                    if (first_word.startswith("/") or 
                        "1kg" in first_word or "1g" in first_word or "1l" in first_word or
                        first_word == "off" or (first_word == "%" and second_word == "off") or
                        "off" in first_word or "off" in first_word.replace("?", "")):
                        continue
                    try:
                        prices.append(float(pm.group(1).replace(",", "")))
                    except ValueError:
                        pass
                price_str = f"₹{min(prices):.2f}" if prices else None
                
                # Extract reviews and delivery time
                rev, rcount = extract_review_score(context)
                dtime = extract_delivery_time(context)
                brand = _guess_brand(title)
                if _is_valid_product(title, product_query):
                    results.append((brand, title, price_str, rev, rcount, dtime, prod_url))
                
        else:
            # Blinkit fallback price-anchor walk
            lines = text.splitlines()
            lookup: list[tuple[int, int, str]] = []
            pos = 0
            for ln in lines:
                lookup.append((pos, pos + len(ln), ln))
                pos += len(ln) + 1
                
            seen_prices = set()
            for pm in price_pat.finditer(text):
                price_val = float(pm.group(1).replace(",", ""))
                price_str = f"₹{price_val:.2f}"
                if price_str in seen_prices:
                    continue
                seen_prices.add(price_str)
                
                price_pos = pm.start()
                name_candidate: str | None = None
                ctx_start = max(0, price_pos - 300)
                ctx_end = min(len(text), price_pos + 200)
                ctx = text[ctx_start:ctx_end]
                
                # Find line containing price and scan upwards for title
                for idx, (cs, ce, ln) in enumerate(lookup):
                    if cs <= price_pos <= ce:
                        for lb in range(idx, max(idx - 6, -1), -1):
                            cand = lookup[lb][2]
                            cand = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", cand)
                            cand = cand.strip(" \t#*-:;|[]()")
                            cand = re.sub(r"\s+", " ", cand).strip()
                            
                            if (len(cand) >= 5
                                    and not re.match(r'^[\d\s₹%.,?]+$', cand)
                                    and not cand.startswith("http")
                                    and len(cand) <= 200):
                                # Strict validation using related terms
                                if _is_valid_product(cand, product_query):
                                    name_candidate = cand
                                    break
                        break
                        
                if not name_candidate:
                    continue
                    
                rev, rcount = extract_review_score(ctx)
                dtime = extract_delivery_time(ctx)
                prod_url = f"https://blinkit.com/s/?q={quote_plus(name_candidate.strip())}"
                brand = _guess_brand(name_candidate)
                if _is_valid_product(name_candidate, product_query):
                    results.append((brand, name_candidate, price_str, rev, rcount, dtime, prod_url))
                
        # Limit to top 20 variants
        return results[:20]
