from crawler import AsyncCrawler
from htmlparser import HTMLParser
import logging
import asyncio
import aiohttp
import time


logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S'
    )


async def main():
    crawler = AsyncCrawler(max_concurrent=5, max_depth=2)

    urls = [
        "https://example.com",
        "https://www.python.org",
        "https://books.toscrape.com",
        "https://quotes.toscrape.com",
        "https://httpbin.org/html"
    ]

    try:
        results = await crawler.crawl(
            start_urls=urls,
            max_pages=30,
            same_domain_only=True
        )

        print(crawler.failed_urls)

        for res in results.values():
            if not res:
                continue

            print('URL:', res['url'])
            print('Title:', res['metadata'].get('title'))
            print('Text_length', len(res['text']))
            print('Links_count', len(res['links']))
            print('Images_count', len(res['images']))
            print('Text:', res['text'][:100])
            print('-' * 100)

    finally:
        await crawler.close()


if __name__ == "__main__":
    asyncio.run(main())
    



