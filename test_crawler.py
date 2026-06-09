import asyncio
from backend.services.crawler import CrawlerService

async def main():
    crawler = CrawlerService(["Blinkit"])
    results = await crawler.crawl("sugar")
    print(f"Got {len(results)} results")
    if results:
        print(results[0])

if __name__ == "__main__":
    asyncio.run(main())
