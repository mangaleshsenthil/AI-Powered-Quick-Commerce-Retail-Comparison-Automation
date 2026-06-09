from dataclasses import dataclass

@dataclass(frozen=True)
class RetailerTarget:
    search_url: str
    search_url_template: str | None = None
    wait_for: str | None = None
    card_selector: str | None = None
    name_selector: str | None = None
    price_selector: str | None = None

RETAILER_TARGETS = {
    "Blinkit": RetailerTarget(
        search_url="https://blinkit.com/",
        search_url_template="https://blinkit.com/s/?q={query}",
    ),
    "BigBasket": RetailerTarget(
        search_url="https://www.bigbasket.com/",
        search_url_template="https://www.bigbasket.com/ps/?q={query}",
    ),
    "DMart": RetailerTarget(
        search_url="https://www.dmart.in/",
        search_url_template="https://www.dmart.in/search?q={query}",
    ),
    "Zepto": RetailerTarget(
        search_url="https://www.zepto.com/",
        search_url_template="https://www.zepto.com/search?query={query}",
    ),
}
