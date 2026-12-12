import asyncio
from urllib.parse import urlparse


# Тут тяжело было понять, почти всё у ии спрашивал

class SemaphoreManager():
    def __init__(self, max_concurrent: int = 10, max_per_domain: int = 3):
        self.global_semaphore = asyncio.Semaphore(max_concurrent)
        self.max_per_domain = max_per_domain
        self.domain_semaphores = dict()
        self.active_tasks = 0


    def get_domain_semaphore(self, url: str) -> asyncio.Semaphore:
        parsed = urlparse(url)
        domain = parsed.hostname

        if domain not in self.domain_semaphores:
            self.domain_semaphores[domain] = asyncio.Semaphore(self.max_per_domain)
            
        return self.domain_semaphores[domain]


    async def acquire(self, url: str) -> None:
        domain_semaphore = self.get_domain_semaphore(url)

        await self.global_semaphore.acquire()
        await domain_semaphore.acquire()
            
        self.active_tasks += 1


    def release(self, url: str) -> None:
        domain_semaphore = self.get_domain_semaphore(url)

        self.global_semaphore.release()
        domain_semaphore.release()

        self.active_tasks -= 1


    def get_stats(self) -> dict:
        return {
            'active_tasks': self.active_tasks,
            'domai_count': len(self.domain_semaphores)
            }


    




    


    



    


    
