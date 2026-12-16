import asyncio
import logging
import time
import tracemalloc

from crawler import AsyncCrawler


logging.disable(logging.INFO)


async def benchmark(max_pages: int):

    crawler = AsyncCrawler(
        max_concurrent=10,
        max_depth=5,
        requests_per_second=5,
        respect_robots=True
    )

    tracemalloc.start()

    start_time = time.perf_counter()

    try:
        results = await crawler.crawl(
            start_urls=["https://books.toscrape.com/"],
            max_pages=max_pages,
            same_domain_only=True
        )

        elapsed = time.perf_counter() - start_time

        current, peak = tracemalloc.get_traced_memory()

        speed = len(results) / elapsed if elapsed > 0 else 0

        print(f"\n========== ТЕСТ {max_pages} СТРАНИЦ ==========")
        print(f"Обработано: {len(results)}")
        print(f"Ошибок: {len(crawler.failed_urls)}")
        print(f"Время: {elapsed:.2f} сек.")
        print(f"Скорость: {speed:.2f} стр/сек")
        print(f"Текущая память: {current / 1024 ** 2:.2f} МБ")
        print(f"Пиковая память: {peak / 1024 ** 2:.2f} МБ")

    finally:
        tracemalloc.stop()
        await crawler.close()


async def main():
    for pages in [100, 500, 1000]:
        await benchmark(pages)


if __name__ == "__main__":
    asyncio.run(main())