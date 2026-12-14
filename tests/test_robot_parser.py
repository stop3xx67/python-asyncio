import pytest
from urllib.robotparser import RobotFileParser
from robot_parser import RobotsParser
from ratelimiter import RateLimiter


@pytest.fixture
def robots():
    robots = RobotsParser(
        user_agent="MyBot/1.0",
        rate_limiter=RateLimiter()
    )

    parser = RobotFileParser()

    parser.parse([
        "User-agent: *",
        "Disallow: /private/",
        "Crawl-delay: 3"
    ])

    robots.cashed_robots["https://example.com/robots.txt"] = {
        "parser": parser
    }

    return robots


def test_allowed_url(robots):
    assert robots.can_fetch("https://example.com/public")


def test_blocked_url(robots):
    assert not robots.can_fetch("https://example.com/private/page")


def test_crawl_delay(robots):
    assert robots.get_crawl_delay("https://example.com/") == 3.0


def test_unknown_domain(robots):
    assert robots.get_crawl_delay("https://unknown.com/") == 0.0