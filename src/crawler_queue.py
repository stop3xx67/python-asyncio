import asyncio



class CrawlerQueue():
    def __init__(self):
        self.queue = asyncio.PriorityQueue()

        self.proccesed_urls = list()
        self.failed_urls = dict()
        self.queued_urls = list()


    def add_url(self, url: str, priority: int = 0) -> None:

        if (
            url in self.proccesed_urls
            or url in self.failed_urls
            or url in self.queued_urls
            ):

            return
        
        self.queue.put_nowait((priority, url))
        self.queued_urls.append(url)


    async def get_next(self) -> str | None:
        if self.queue.empty():
            return None

        priority, url = await self.queue.get()

        return url


    def mark_processed(self, url: str):
        if url in self.queued_urls:
            self.proccesed_urls.append(url)
            self.queued_urls.remove(url)


    def mark_failed(self, url: str, error: str):
        if url in self.queued_urls:
            self.failed_urls[url] = error
            self.queued_urls.remove(url)


    def get_stats(self) -> dict:
        return {
            'queued': self.queue.qsize(),
            'processed': len(self.proccesed_urls),
            'failed': len(self.failed_urls)
            }


