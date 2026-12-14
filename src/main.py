import asyncio
import logging
from crawler import AsyncCrawler


async def main():
    logging.basicConfig(level=logging.INFO)

    crawler = AsyncCrawler(
        max_concurrent=5,
        requests_per_second=2.0,
        respect_robots=True,
        min_delay=0.5,
        jitter=0.3,
        user_agent="MyBot/1.0",
        max_retries=3,
        base_delay=1.0
    )

    try:
        results = await crawler.crawl(
            start_urls=["https://quotes.toscrape.com/"],
            max_pages=10,
            same_domain_only=True
        )

        print(f"Собрано страниц: {len(results)}")
        print(crawler.get_request_stats())

    finally:
        await crawler.close()


if __name__ == "__main__":
    asyncio.run(main())