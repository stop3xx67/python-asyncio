import asyncio
import aiohttp
import logging
import htmlparser


class AsyncCrawler():
    def __init__(self, max_concurrent: int = 10):

        self.timeout = aiohttp.ClientTimeout(
            total=20,
            connect=5,
            sock_read=10
            )

        self.connector = aiohttp.TCPConnector(
            limit=10,
            limit_per_host=3
            )

        self.semaphore = asyncio.Semaphore(max_concurrent)

        self.session = aiohttp.ClientSession(
            timeout=self.timeout,
            connector=self.connector
            )

        self.logging = logging.getLogger(__name__)
        self.parser = htmlparser.HTMLParser()


    async def fetch_url(self, url: str) -> str:
        async with self.semaphore:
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

        



        

