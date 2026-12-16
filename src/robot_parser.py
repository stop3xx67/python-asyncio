import aiohttp
import asyncio
from urllib.parse import urljoin, urlparse
from urllib.robotparser import RobotFileParser
import logging


class RobotsParser():
    def __init__(self, user_agent, rate_limiter):
        self.cashed_robots = dict()
        self.user_agent = user_agent
        self.rate_limiter = rate_limiter


    async def fetch_robots(self, base_url: str) -> dict:
        absolute_url = urljoin(base_url, '/robots.txt')

        if absolute_url in self.cashed_robots:
            return self.cashed_robots[absolute_url]

        domain = urlparse(base_url).hostname
        await self.rate_limiter.acquire(domain)

        try:
        
            async with aiohttp.ClientSession() as session:
                async with session.get(absolute_url) as response:

                    if response.status == 200:
                        res = await response.text()

                        robot_parser = RobotFileParser()
                        robot_parser.parse(res.splitlines())

                        self.cashed_robots[absolute_url] = {'parser': robot_parser}
                        return self.cashed_robots[absolute_url]

                    elif response.status == 404:
                        robot_parser = RobotFileParser()
                        robot_parser.allow_all = True

                        self.cashed_robots[absolute_url] = {'parser': robot_parser}
                        return self.cashed_robots[absolute_url]

                    elif response.status in (401, 403):
                        robot_parser = RobotFileParser()
                        robot_parser.disallow_all  = True

                        self.cashed_robots[absolute_url] = {'parser': robot_parser}
                        return self.cashed_robots[absolute_url]

                    else:
                        robot_parser = RobotFileParser()
                        robot_parser.disallow_all  = True

                        logging.warning(
                            f"Failed to fetch robots.txt: {absolute_url}, "
                            f"status: {response.status}"
                        )

                        return {'parser': robot_parser}

                    
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            robot_parser = RobotFileParser()
            robot_parser.disallow_all  = True

            return {'parser': robot_parser}


    def can_fetch(self, url: str, user_agent: str = "*") -> bool:
        link = urljoin(url, "/robots.txt")

        if link not in self.cashed_robots:
            return False

        parser = self.cashed_robots[link]['parser']
        return parser.can_fetch(user_agent, url)


    def get_crawl_delay(self, url: str, user_agent: str = "*") -> float:
        link = urljoin(url, "/robots.txt")

        if link in self.cashed_robots:
            delay = self.cashed_robots[link]['parser'].crawl_delay(user_agent)

            if delay is not None:
                return float(delay)

        return 0.0

            


