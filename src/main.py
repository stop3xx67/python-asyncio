from crawler import AsyncCrawler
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
        "https://httpbin.org/delay/1",
        "https://httpbin.org/delay/2",
        "https://httpbin.org/delay/3",
        "https://httpbin.org/delay/4"
    ]

    start1 = time.perf_counter()

    for url in urls:
        await crawler.fetch_url(url)

    elapsed1 = time.perf_counter() - start1
    print(f"Время выполнения для fetch_url: {elapsed1:.2f} секунд")

    start2 = time.perf_counter()

    await crawler.fetch_urls(urls)

    elapsed2 = time.perf_counter() - start2
    print(f"Время выполнения для fetch_urls: {elapsed2:.2f} секунд")

    await crawler.close()

    return elapsed1, elapsed2

if __name__ == "__main__":
    asyncio.run(main())



