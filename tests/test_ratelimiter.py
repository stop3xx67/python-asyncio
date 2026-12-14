import asyncio
import time
import pytest

from ratelimiter import RateLimiter


@pytest.mark.asyncio
async def test_same_domain():
    limiter = RateLimiter(requests_per_second=2.0)

    await limiter.acquire("example.com")

    start = time.monotonic()

    await limiter.acquire("example.com")

    elapsed = time.monotonic() - start

    assert elapsed >= 0.49


@pytest.mark.asyncio
async def test_different_domains2():
    limiter = RateLimiter(
        requests_per_second=2.0,
        per_domain=True
    )

    await limiter.acquire("example.com")

    start = time.monotonic()

    await limiter.acquire("google.com")

    elapsed = time.monotonic() - start

    assert elapsed < 0.1


@pytest.mark.asyncio
async def test_different_domains():
    limiter = RateLimiter(
        requests_per_second=2.0,
        per_domain=False
    )

    await limiter.acquire("example.com")

    start = time.monotonic()

    await limiter.acquire("google.com")

    elapsed = time.monotonic() - start

    assert elapsed >= 0.49


@pytest.mark.asyncio
async def test_min_delay():
    limiter = RateLimiter(requests_per_second=10.0)

    await limiter.acquire("example.com")

    start = time.monotonic()

    await limiter.acquire("example.com", min_delay=0.5)

    assert time.monotonic() - start >= 0.49


@pytest.mark.asyncio
async def test_jitter():
    limiter = RateLimiter(
        requests_per_second=10.0,
        jitter=0.3
    )

    await limiter.acquire("example.com")

    start = time.monotonic()

    await limiter.acquire("example.com")

    elapsed = time.monotonic() - start

    assert elapsed >= 0.09
    assert elapsed < 0.5
    