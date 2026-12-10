import pytest
from main import main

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
    without_asyncio, with_asyncio = await main()
    assert without_asyncio > with_asyncio

