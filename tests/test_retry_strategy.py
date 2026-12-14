import pytest
from crawler import AsyncCrawler


@pytest.mark.asyncio
async def test_retry_503():
    crawler = AsyncCrawler(
        respect_robots=False,
        max_retries=2
    )

    try:
        result = await crawler.fetch_url(
            "https://httpbin.org/status/503"
        )

        assert result == ""
        assert crawler.total_requests == 3

    finally:
        await crawler.close()


@pytest.mark.asyncio
async def test_no_retry_404():
    crawler = AsyncCrawler(respect_robots=False)

    try:
        result = await crawler.fetch_url(
            "https://httpbin.org/status/404"
        )

        assert result == ""
        assert crawler.total_requests == 1

    finally:
        await crawler.close()


@pytest.mark.asyncio
async def test_error_stats():
    crawler = AsyncCrawler(
        respect_robots=False,
        max_retries=2
    )

    try:
        await crawler.fetch_url("https://httpbin.org/status/503")
        await crawler.fetch_url("https://httpbin.org/status/404")

        stats = crawler.get_error_stats()

        assert stats["total"] == 4
        assert stats["errors_by_type"]["TransientError"] == 3
        assert stats["errors_by_type"]["PermanentError"] == 1

    finally:
        await crawler.close()