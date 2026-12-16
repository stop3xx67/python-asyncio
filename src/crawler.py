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
from sitemap_parser import SitemapParser
from crawler_stats import CrawlerStats
import json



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

        self.sitemap_parser = SitemapParser(
            fetch_url=self.fetch_url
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

        self.stats = CrawlerStats(
            failed_urls=self.failed_urls,
            processed_urls=self.processed_urls,
            start_time=self.start_time,
            blocked_urls=self.blocked_urls
        )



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

            tasks = [
                asyncio.create_task(self.fetch_and_parse(url))
                for url in batch
            ]

            pending = set(tasks)

            while pending:
                self.log_progress(
                    self.start_time,
                    max_pages,
                    active_tasks=len(pending)
                )

                _, pending = await asyncio.wait(
                    pending,
                    timeout=1
                )

            parsed_information = await asyncio.gather(
                *tasks,
                return_exceptions=True
            )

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

                    self.stats.record_domain(url)
                        
                except Exception as e:
                    self.queue.mark_failed(url, e)
                    self.failed_urls[url] = e
                    continue

            self.log_progress(self.start_time, max_pages=max_pages)

        return self.processed_urls


    def log_progress(
        self,
        start_time: float,
        max_pages: int,
        active_tasks: int = 0
        ) -> None:

        processed = len(self.processed_urls)
        failed = len(self.failed_urls)
        queued = self.queue.get_stats()["queued"]

        completed = len(self.visited_urls) - active_tasks

        elapsed = time.perf_counter() - start_time

        speed = completed / elapsed if elapsed > 0 else 0

        progress = (
            completed / max_pages * 100
            if max_pages > 0 else 0
        )

        remaining_pages = max(max_pages - completed, 0)

        eta = (
            f"{remaining_pages / speed:.1f} сек."
            if speed > 0 else "Вычисляется..."
        )

        self.logging.info(
            f"Прогресс: {completed}/{max_pages} ({progress:.1f}%) | "
            f"Успешно: {processed} | "
            f"Ошибок: {failed} | "
            f"В очереди: {queued} | "
            f"Скорость: {speed:.2f} стр/сек | "
            f"Осталось: {eta} | "
            f"Активных задач: {active_tasks}"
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

                self.stats.record_status(response.status)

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


    def get_stats(self) -> dict:
        self.stats.blocked_urls = self.blocked_urls
        return self.stats.get_stats()


    def export_to_json(self, filename: str):
        stats = self.get_stats()
        with open(filename, 'w', encoding='utf-8') as f:
            json.dump(stats, f, ensure_ascii=False, indent=4)


    def export_to_html_report(self, filename: str) -> None:
        from html import escape

        stats = self.get_stats()

        total = max(stats["total_pages"], 1)
        total_responses = max(sum(stats["status_codes"].values()), 1)

        status_rows = ""
        domain_rows = ""

        for status, count in stats["status_codes"].items():
            status_rows += f"""
                <tr>
                    <td>{status}</td>
                    <td>{count}</td>
                    <td><progress value="{count}" max="{total_responses}"></progress></td>
                </tr>
            """

        for domain, count in stats["top_domains"].items():
            domain_rows += f"""
                <tr>
                    <td>{escape(domain)}</td>
                    <td>{count}</td>
                    <td><progress value="{count}" max="{total}"></progress></td>
                </tr>
            """

        html = f"""
        <!DOCTYPE html>
        <html lang="ru">
        <head>
            <meta charset="UTF-8">
            <title>Отчёт AsyncCrawler</title>

            <style>
                body {{
                    font-family: Arial, sans-serif;
                    background: #f4f6f9;
                    color: #333;
                    max-width: 900px;
                    margin: 40px auto;
                    padding: 20px;
                }}

                table {{
                    width: 100%;
                    border-collapse: collapse;
                    background: white;
                    margin-bottom: 30px;
                }}

                th, td {{
                    padding: 12px;
                    border: 1px solid #ddd;
                    text-align: left;
                }}

                th {{
                    background: #2563eb;
                    color: white;
                }}

                progress {{
                    width: 100%;
                    height: 20px;
                }}

                .success {{
                    accent-color: green;
                }}

                .failed {{
                    accent-color: red;
                }}
            </style>
        </head>

        <body>
            <h1>Отчёт AsyncCrawler</h1>

            <h2>Общая статистика</h2>

            <table>
                <tr>
                    <th>Показатель</th>
                    <th>Значение</th>
                </tr>
                <tr>
                    <td>Всего страниц</td>
                    <td>{stats['total_pages']}</td>
                </tr>
                <tr>
                    <td>Успешно обработано</td>
                    <td>{stats['successful']}</td>
                </tr>
                <tr>
                    <td>Ошибок</td>
                    <td>{stats['failed']}</td>
                </tr>
                <tr>
                    <td>Заблокировано</td>
                    <td>{stats['blocked']}</td>
                </tr>
                <tr>
                    <td>Средняя скорость</td>
                    <td>{stats['speed']} стр/сек</td>
                </tr>
                <tr>
                    <td>Время работы</td>
                    <td>{stats['elapsed_time']} сек.</td>
                </tr>
            </table>

            <h2>Результаты обработки</h2>

            <p>Успешные страницы — {stats['successful']}</p>
            <progress class="success"
                    value="{stats['successful']}"
                    max="{total}">
            </progress>

            <p>Неудачные страницы — {stats['failed']}</p>
            <progress class="failed"
                    value="{stats['failed']}"
                    max="{total}">
            </progress>

            <h2>Распределение HTTP-статусов</h2>

            <table>
                <tr>
                    <th>HTTP-статус</th>
                    <th>Количество</th>
                    <th>Распределение</th>
                </tr>
                {status_rows}
            </table>

            <h2>Топ доменов</h2>

            <table>
                <tr>
                    <th>Домен</th>
                    <th>Количество страниц</th>
                    <th>Распределение</th>
                </tr>
                {domain_rows}
            </table>
        </body>
        </html>
        """

        with open(filename, "w", encoding="utf-8") as f:
            f.write(html)




class AdvancedCrawler(AsyncCrawler):

    @classmethod
    def from_config(cls, file_name: str):
        with open(file_name, "r", encoding="utf-8") as f:
            config = json.load(f)

        storage_config = config.get("storage")
        storage = None

        if storage_config:
            storage_type = storage_config["type"]
            filename = storage_config["filename"]

            if storage_type == "json":
                storage = JSONStorage(filename)

            elif storage_type == "sqlite":
                storage = SQLiteStorage(filename)

            elif storage_type == "csv":
                storage = CSVStorage(filename)

            else:
                raise ValueError("Неправильный тип хранилища")

        crawler = cls(
            max_concurrent=config.get("max_concurrent", 10),
            max_depth=config.get("max_depth", 2),
            requests_per_second=config.get("requests_per_second", 1.0),
            respect_robots=config.get("respect_robots", True),
            min_delay=config.get("min_delay", 0.0),
            max_retries=config.get("max_retries", 3),
            storage=storage
        )

        crawler.start_urls = config.get("start_urls", [])
        crawler.sitemap_url = config.get("sitemap_url")
        crawler.max_pages = config.get("max_pages", 100)
        crawler.same_domain_only = config.get("same_domain_only", False)
        crawler.exclude_patterns = config.get("exclude_patterns", [])
        crawler.include_patterns = config.get("include_patterns", [])

        return crawler

    async def crawl(self) -> dict:
        if isinstance(self.storage, SQLiteStorage):
            if getattr(self.storage, "connection", None) is None:
                await self.storage.init_db()

        start_urls = self.start_urls.copy()

        if self.sitemap_url:
            self.logging.info(f"Загрузка sitemap: {self.sitemap_url}")

            sitemap_urls = await self.sitemap_parser.fetch_sitemap(
                self.sitemap_url
            )

            self.logging.info(
                f"Найдено ссылок в sitemap: {len(sitemap_urls)}"
            )

            if self.same_domain_only:
                domains = {
                    urlparse(url).hostname
                    for url in (start_urls or [self.sitemap_url])
                }

                sitemap_urls = [
                    url for url in sitemap_urls
                    if urlparse(url).hostname in domains
                ]

            start_urls.extend(sitemap_urls)

        start_urls = list(dict.fromkeys(start_urls))

        return await super().crawl(
            start_urls=start_urls,
            max_pages=self.max_pages,
            same_domain_only=self.same_domain_only,
            exclude_patterns=self.exclude_patterns,
            include_patterns=self.include_patterns
        )