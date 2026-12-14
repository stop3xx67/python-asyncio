from semaphore_manager import SemaphoreManager
import time
import asyncio
import random


class RateLimiter():
    def __init__(self, requests_per_second: float = 1.0, per_domain: bool = True, jitter: float = 0.0):
        self.requests_per_second = requests_per_second
        self.per_domain = per_domain
        self.interval = 1 / requests_per_second
        self.last_request_time = dict()
        self.locks = dict()
        self.jitter = jitter


    async def acquire(self, domain: str = None, min_delay: float = 0.0):
        if self.per_domain:
            key = domain
        else:
            key = 'global'

        if key not in self.locks:
            self.locks[key] = asyncio.Lock()
        
        async with self.locks[key]:
            jitter = random.uniform(0, self.jitter)
            interval = max(self.interval, min_delay) + jitter

            current_time = time.monotonic()
            last_time = self.last_request_time.get(key, 0)

            if current_time - last_time < interval:
                await asyncio.sleep(interval - (current_time - last_time))

            self.last_request_time[key] = time.monotonic()




