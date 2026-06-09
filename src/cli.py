import argparse
import asyncio

from src.config.settings import DEFAULT_PRODUCTS, DEFAULT_RETAILERS
from src.pipeline import CrawlPipeline


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the quick commerce crawl pipeline.")
    parser.add_argument(
        "--retailers",
        default=",".join(DEFAULT_RETAILERS),
        help="Comma-separated retailer list.",
    )
    parser.add_argument(
        "--products",
        default=",".join(DEFAULT_PRODUCTS),
        help="Comma-separated product list.",
    )
    args = parser.parse_args()

    retailers = [item.strip() for item in args.retailers.split(",") if item.strip()]
    products = [item.strip() for item in args.products.split(",") if item.strip()]

    pipeline = CrawlPipeline(retailers=retailers, products=products)
    results = asyncio.run(pipeline.run())
    print(f"Wrote {len(results)} crawl results to data/results.sqlite3")


if __name__ == "__main__":
    main()
