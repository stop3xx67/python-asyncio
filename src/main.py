import asyncio
import json
from crawler import AsyncCrawler
import logging


async def main():
    logging.basicConfig(level=logging.INFO)

    crawler = AsyncCrawler(respect_robots=False)

    urls = [
        'https://httpbin.org/status/200',
        'https://httpbin.org/status/503',
        'https://httpbin.org/status/404'
        ]

    await crawler.fetch_urls(urls)
    stats = crawler.get_error_stats()

    print(stats)

    with open("error_report.json", "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=4)

    await crawler.close()


if __name__ == "__main__":
    asyncio.run(main())