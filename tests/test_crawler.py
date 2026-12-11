import pytest
from main import main
import time

from crawler import AsyncCrawler


@pytest.mark.asyncio
async def test_fetch_url():
    try:
        crawler = AsyncCrawler(max_concurrent=5)
        url = "https://example.com"
        res = await crawler.fetch_url(url)
        assert isinstance(res, str)
        assert res != ""
    finally:
        await crawler.close()


@pytest.mark.asyncio
async def test_invalid_url():
    try:
        crawler = AsyncCrawler(max_concurrent=5)
        url = "https://nonexistent-domain.invalid"
        res = await crawler.fetch_url(url)
        assert res == ""
    finally:
        await crawler.close()


@pytest.mark.asyncio
async def test_delay():
    try:
        crawler = AsyncCrawler(max_concurrent=5)
        url = "https://httpbin.org/delay/11"
        res = await crawler.fetch_url(url)
        assert res == ""
    finally:
        await crawler.close()


@pytest.mark.asyncio
async def test_production():
    crawler = AsyncCrawler(max_concurrent=5)

    urls = [
        "https://httpbin.org/delay/1",
        "https://httpbin.org/delay/2",
        "https://httpbin.org/delay/3"
    ]

    try:
        start = time.perf_counter()

        for url in urls:
            await crawler.fetch_url(url)

        without_asyncio = time.perf_counter() - start

        start = time.perf_counter()

        await crawler.fetch_urls(urls)

        with_asyncio = time.perf_counter() - start

        assert without_asyncio > with_asyncio

    finally:
        await crawler.close()
