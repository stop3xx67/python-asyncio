import asyncio
import aiohttp
import logging
from htmlparser import HTMLParser
from semaphore_manager import SemaphoreManager
from crawler_queue import CrawlerQueue
from ratelimiter import RateLimiter
from robot_parser import RobotsParser
from retry_strategy import RetryStrategy
from urllib.parse import urlparse
import time
from exceptions import TransientError, PermanentError, NetworkError, ParseError
from data_storage import CSVStorage, SQLiteStorage, JSONStorage, DataStorage
from datetime import datetime, UTC



class AsyncCrawler():
    def __init__(self,
                 max_concurrent: int = 10,
                 max_depth: int = 2,
                 requests_per_second: float = 1.0,
                 respect_robots: bool = True,
                 min_delay: float = 0.0,
                 max_retries: int = 3,
                 jitter: float = 0.0,
                 user_agent: str = "MyBot/1.0",
                 backoff_factor: float = 2.0,
                 total: float = 20,
                 connect: float = 5,
                 sock_read: float = 10,
                 storage: DataStorage = None
                 ):

        self.user_agent = user_agent

        self.total = total
        self.connect = connect
        self.sock_read = sock_read

        self.timeout = aiohttp.ClientTimeout(
            total=total,
            connect=connect,
            sock_read=sock_read
            )

        self.connector = aiohttp.TCPConnector(
            limit=10,
            limit_per_host=3
            )

        self.semaphore_manager = SemaphoreManager(
            max_concurrent=max_concurrent,
            max_per_domain=3
            )

        self.session = aiohttp.ClientSession(
            timeout=self.timeout,
            connector=self.connector,
            headers={'User-Agent': self.user_agent}
            )

        self.rate_limeter = RateLimiter(
            requests_per_second=requests_per_second,
            per_domain=True,
            jitter=jitter
            )

        self.retry_strategy = RetryStrategy(
            max_retries=max_retries,
            backoff_factor=backoff_factor
            )

        self.logging = logging.getLogger(__name__)
        self.parser = HTMLParser()
        self.queue = CrawlerQueue()

        self.visited_urls = set()
        self.processed_urls = dict()
        self.failed_urls = dict()

        self.max_depth = max_depth
        self.url_depths = dict()

        self.max_concurrent = max_concurrent

        self.start_time = time.perf_counter()

        self.robots_parser = RobotsParser(
            user_agent=self.user_agent,
            rate_limiter=self.rate_limeter
        )

        self.respect_robots = respect_robots

        self.min_delay = min_delay

        self.total_requests = 0
        self.blocked_urls = 0

        self.last_request_time = None
        self.total_request_delay = 0.0
        self.delay_count = 0

        self.permanent_errors_urls = set()
        self.storage = storage


    async def fetch_url(self, url: str, info: dict | None = None) -> str:
        delay = self.min_delay

        if self.respect_robots:
            await self.robots_parser.fetch_robots(url)

            if not self.robots_parser.can_fetch(url, self.user_agent):
                self.blocked_urls += 1
                self.logging.warning(f"Blocked by robots.txt: {url}")
                return ""

            robots_delay = self.robots_parser.get_crawl_delay(
                url, self.user_agent
            )

            delay = max(delay, robots_delay)

        try:
            result = await self.retry_strategy.execute_with_retry(
                self.fetch_ones,
                url,
                delay,
                pass_attempt=True,
                info=info
            )

            return result

        except (TransientError, PermanentError, NetworkError) as e:
            if isinstance(e, PermanentError):
                self.permanent_errors_urls.add(url)

            self.logging.error(f"Error fetching url: {url} - {e}")
            self.failed_urls[url] = str(e)
            return ""

        

    async def fetch_urls(self, urls: list[str]) -> dict[str, str]:
        tasks = [self.fetch_url(url) for url in urls]
        results = await asyncio.gather(*tasks)

        res = dict(zip(urls, results))

        return res


    async def close(self):
        try:
            await self.session.close()
        finally:
            if self.storage is not None:
                await self.storage.close()


    async def fetch_and_parse(self, url: str) -> dict:
        info = {}

        html = await self.fetch_url(url, info)

        if html == "":
            return {}

        try:
            parsed_information = await self.parser.parse_html(
                html=html,
                url=url
            )

        except ParseError as e:
            self.failed_urls[url] = str(e)

            errors = self.retry_strategy.errors_by_type
            errors["ParseError"] = errors.get("ParseError", 0) + 1

            self.logging.error(f"Error parsing url: {url} - {e}")
            return {}

        if not parsed_information:
            return {}

        parsed_information.update(info)

        return parsed_information


    async def crawl(
            self,
            start_urls: list[str],
            max_pages: int = 100,
            same_domain_only: bool = False,
            exclude_patterns: list[str] = None,
            include_patterns: list[str] = None
            ) -> dict:

        if same_domain_only:
            domains = list()

            for url in start_urls:
                domain = urlparse(url).hostname
                domains.append(domain)

        for url in start_urls:

            self.queue.add_url(url)
            self.url_depths[url] = 0

        while self.queue.get_stats()['queued'] > 0:
            batch = list()

            for _ in range(self.max_concurrent):
                if len(self.visited_urls) >= max_pages:
                    break

                url = await self.queue.get_next()

                if url is None:
                    break

                if url in self.visited_urls:
                    continue

                batch.append(url)   
                self.visited_urls.add(url)

            if not batch:
                break

            parsed_information = await asyncio.gather(*[self.fetch_and_parse(url) for url in batch], return_exceptions=True)

            for url, result in zip(batch, parsed_information):
                try:
                    
                    if isinstance(result, BaseException):
                        self.queue.mark_failed(url, str(result))
                        self.failed_urls[url] = str(result)
                        print(type(result).__name__, repr(result))
                        continue

                    if not result:
                        error = 'Failed to fetch page'

                        self.queue.mark_failed(url, error)
                        self.failed_urls[url] = error
                        continue

                    if self.storage is not None:
                        try:
                            await self.storage.save(result)
                        except Exception as e:
                            self.logging.error(
                                f"Ошибка сохранения {url}: {e}"
                            )

                    for new_url in result['links']:
                        if same_domain_only and urlparse(new_url).hostname not in domains:
                            continue

                        if exclude_patterns and any(pattern in new_url for pattern in exclude_patterns):
                            continue

                        if include_patterns and not any(pattern in new_url for pattern in include_patterns):
                            continue

                        if new_url in self.visited_urls:
                            continue

                        new_depth = self.url_depths[url] + 1

                        if new_depth > self.max_depth:
                            continue
                        
                        self.url_depths[new_url] = new_depth
                        self.queue.add_url(new_url, self.url_depths[new_url])

                    self.queue.mark_processed(url)
                    self.processed_urls[url] = result
                        
                except Exception as e:
                    self.queue.mark_failed(url, e)
                    self.failed_urls[url] = e
                    continue

            self.log_progress(self.start_time)

        return self.processed_urls


    def log_progress(self, start_time: float) -> None:
        processed = len(self.processed_urls)
        queued = self.queue.get_stats()['queued']
        failed = len(self.failed_urls)

        elapsed = time.perf_counter() - start_time
        speed = processed / elapsed if elapsed > 0 else 0

        self.logging.info(
            f"Processed: {processed} | "
            f"Queued: {queued} | "
            f"Failed: {failed} | "
            f"Speed: {speed:.2f} pages/sec"
        )


    def get_request_stats(self) -> dict:
        elapsed = time.perf_counter() - self.start_time

        return {
            "total_requests": self.total_requests,

            "requests_per_second": (
                self.total_requests / elapsed if elapsed > 0 else 0
            ),

            "average_delay": (
                self.total_request_delay / self.delay_count
                if self.delay_count > 0 else 0
            ),

            "blocked_urls": self.blocked_urls
        }


    async def fetch_ones(
        self,
        url: str,
        delay: float = 0.0,
        attempt: int = 0,
        info: dict | None = None
        ) -> str:

        client_timeout = aiohttp.ClientTimeout(
            total=self.total * (2 ** attempt),
            connect=self.connect * (2 ** attempt),
            sock_read=self.sock_read * (2 ** attempt)
        )

        await self.semaphore_manager.acquire(url)

        try:
            self.logging.info(f"Получение данных с {url}")

            await self.rate_limeter.acquire(
                urlparse(url).hostname, delay
            )

            current_time = time.perf_counter()

            if self.last_request_time is not None:
                self.total_request_delay += current_time - self.last_request_time
                self.delay_count += 1

            self.last_request_time = current_time
            self.total_requests += 1

            async with self.session.get(
                url, timeout=client_timeout
            ) as response:

                if response.status == 200:
                    html = await response.text()

                    if info is not None:
                        info.update({
                            "status_code": response.status,
                            "content_type": response.content_type,
                            "crawled_at": datetime.now(UTC)
                        })

                    return html

                elif response.status in (429, 500, 502, 503, 504):
                    raise TransientError(
                        f"Ошибка {response.status} при запросе {url}"
                    )

                else:
                    raise PermanentError(
                        f"Ошибка {response.status} при запросе {url}"
                    )

        except asyncio.TimeoutError as e:
            raise TransientError(str(e)) from e

        except aiohttp.ClientError as e:
            raise NetworkError(str(e)) from e

        finally:
            self.semaphore_manager.release(url)