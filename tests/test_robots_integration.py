import pytest
from urllib.robotparser import RobotFileParser
from crawler import AsyncCrawler


@pytest.mark.asyncio
async def test_blocked_request():
    crawler = AsyncCrawler(respect_robots=True)

    try:
        parser = RobotFileParser()

        parser.parse([
            "User-agent: *",
            "Disallow: /private/"
        ])

        crawler.robots_parser.cashed_robots[
            "https://example.com/robots.txt"
        ] = {"parser": parser}

        result = await crawler.fetch_url(
            "https://example.com/private/page"
        )

        assert result == ""
        assert crawler.blocked_urls == 1
        assert crawler.total_requests == 0

    finally:
        await crawler.close()