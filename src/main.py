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
    crawler = AsyncCrawler(max_concurrent=5)

    urls = [
        "https://example.com",
        "https://www.python.org",
        "https://books.toscrape.com",
        "https://quotes.toscrape.com",
        "https://httpbin.org/html"
    ]

    try:
        results = await asyncio.gather(
            *[crawler.fetch_and_parse(url) for url in urls]
        )

        for res in results:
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



