import asyncio
import logging
import time
from http.client import HTTPConnection

from crawler import AsyncCrawler
from htmlparser import HTMLParser


logging.disable(logging.INFO)


def sync_crawl(count):
    parser = HTMLParser()
    connection = HTTPConnection("127.0.0.1", 8080, timeout=10)
    results = {}

    try:
        with asyncio.Runner() as runner:
            for i in range(count):
                url = f"http://127.0.0.1:8080/{i}"

                connection.request("GET", f"/{i}")
                response = connection.getresponse()

                html = response.read().decode("utf-8")

                if response.status == 200:
                    results[url] = runner.run(
                        parser.parse_html(html=html, url=url)
                    )

        return results

    finally:
        connection.close()


async def async_crawl(count):
    crawler = AsyncCrawler(
        max_concurrent=10,
        max_depth=0,
        requests_per_second=1000,
        respect_robots=False
    )

    urls = [
        f"http://127.0.0.1:8080/{i}"
        for i in range(count)
    ]

    try:
        return await crawler.crawl(
            start_urls=urls,
            max_pages=count
        )

    finally:
        await crawler.close()


def main():
    for count in [100, 500, 1000]:

        print(f"\n========== {count} СТРАНИЦ ==========")

        start = time.perf_counter()

        sync_results = sync_crawl(count)

        sync_time = time.perf_counter() - start

        start = time.perf_counter()

        async_results = asyncio.run(async_crawl(count))

        async_time = time.perf_counter() - start

        print(f"Синхронно: {sync_time:.2f} сек.")
        print(f"Асинхронно: {async_time:.2f} сек.")

        print(f"Обработано синхронно: {len(sync_results)}")
        print(f"Обработано асинхронно: {len(async_results)}")

        if len(sync_results) == len(async_results) == count:
            print(f"Ускорение: {sync_time / async_time:.2f}x")
        else:
            print("Количество обработанных страниц не совпадает")


if __name__ == "__main__":
    main()