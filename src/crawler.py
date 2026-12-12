import asyncio
import aiohttp
import logging
from htmlparser import HTMLParser
from semaphore_manager import SemaphoreManager
from crawler_queue import CrawlerQueue
from urllib.parse import urlparse
import time


class AsyncCrawler():
    def __init__(self, max_concurrent: int = 10, max_depth: int = 2):

        self.timeout = aiohttp.ClientTimeout(
            total=20,
            connect=5,
            sock_read=10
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
            connector=self.connector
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


    async def fetch_url(self, url: str) -> str:
        await self.semaphore_manager.acquire(url)

        try:
            self.logging.info(f"Получение данных с {url}")
            
            async with self.session.get(url) as response:

                response.raise_for_status()
                res = await response.text()
                self.logging.info(f"Получено {response.status} с {url}")
                return res
                
        except aiohttp.ClientResponseError as e:
            self.logging.error(f"Ошибка при получении данных с {url}: {type(e).__name__}")
            return ""

        except asyncio.TimeoutError as e:
            self.logging.error(f"Превышено время ожидания для {url}, {type(e).__name__}")
            return ""

        except aiohttp.ClientError as e:
            self.logging.error(f"Ошибка при получении данных с {url}: {type(e).__name__}")
            return ""

        finally:
            self.semaphore_manager.release(url)
            

    async def fetch_urls(self, urls: list[str]) -> dict[str, str]:
        tasks = [self.fetch_url(url) for url in urls]
        results = await asyncio.gather(*tasks)

        res = dict(zip(urls, results))

        return res


    async def close(self):
        await self.session.close()


    async def fetch_and_parse(self, url: str) -> dict:
        html = await self.fetch_url(url)
        if html == "":
            return {}


        parsed_information = await self.parser.parse_html(
            html=html,
            url=url
            )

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