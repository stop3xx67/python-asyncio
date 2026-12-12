import pytest
from crawler_queue import CrawlerQueue
from crawler import AsyncCrawler


@pytest.mark.asyncio
async def test_priority_queue():
    queue = CrawlerQueue()

    queue.add_url("https://example.com/third", priority=3)
    queue.add_url("https://example.com/first", priority=1)
    queue.add_url("https://example.com/second", priority=2)

    first = await queue.get_next()
    second = await queue.get_next()
    third = await queue.get_next()

    assert first == "https://example.com/first"
    assert second == "https://example.com/second"
    assert third == "https://example.com/third"


@pytest.mark.asyncio
async def test_depth_limit():
    crawler = AsyncCrawler(max_depth=1)

    try:
        results = await crawler.crawl(
            start_urls=["https://quotes.toscrape.com"],
            max_pages=20
        )

        assert len(results) > 0
        assert all(
            depth <= 1 for depth in crawler.url_depths.values()
        )

    finally:
        await crawler.close()


@pytest.mark.asyncio
async def test_url_filtering():
    crawler = AsyncCrawler(max_depth=1)

    try:
        results = await crawler.crawl(
            start_urls=["https://quotes.toscrape.com"],
            max_pages=20,
            same_domain_only=True,
            exclude_patterns=["/login"],
            include_patterns=["/tag/"]
        )

        assert len(results) > 1

        for url in results:
            assert url.startswith("https://quotes.toscrape.com")
            assert "/login" not in url

            if url != "https://quotes.toscrape.com":
                assert "/tag/" in url

    finally:
        await crawler.close()


@pytest.mark.asyncio
async def test_no_duplicates():
    crawler = AsyncCrawler(max_depth=0)

    try:
        url = "https://quotes.toscrape.com"

        results = await crawler.crawl(
            start_urls=[url, url, url],
            max_pages=10
        )

        assert len(results) == 1
        assert len(crawler.visited_urls) == 1
        assert crawler.queue.get_stats()["processed"] == 1

    finally:
        await crawler.close()