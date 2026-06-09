from dataclasses import dataclass


@dataclass(frozen=True)
class CrawlSettings:
    timeout_seconds: int = 30
    retries: int = 2
    max_concurrency: int = 3
    user_agent: str = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0 Safari/537.36"


DEFAULT_PRODUCTS = [
    "Palm Oil",
    "Toor Dal",
    "Basmati Rice",
    "Sugar",
    "Atta (Wheat Flour)",
]

DEFAULT_RETAILERS = [
    "Blinkit",
    "BigBasket",
    "DMart",
    "Zepto",
]
