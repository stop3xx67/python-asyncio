from urllib.parse import urlparse
import time


class CrawlerStats():
    def __init__(self, failed_urls, processed_urls, start_time, blocked_urls):
        self.failed_urls = failed_urls
        self.processed_urls = processed_urls
        self.start_time = start_time
        self.blocked_urls = blocked_urls
        self.status_stats = dict()
        self.domain_stats = dict()


    def record_status(self, status_code: int) -> None:
        self.status_stats[status_code] = self.status_stats.get(status_code, 0) + 1


    def record_domain(self, url: str) -> None:
        domain = urlparse(url).hostname

        if domain is None:
            return

        self.domain_stats[domain] = self.domain_stats.get(domain, 0) + 1


    def get_stats(self) -> dict:
        successful = len(self.processed_urls)
        failed = len(self.failed_urls)
        total_pages = successful + failed

        elapsed = time.perf_counter() - self.start_time

        speed = successful / elapsed if elapsed > 0 else 0

        top_domains = dict(sorted(
            self.domain_stats.items(),
            key=lambda item: item[1],
            reverse=True
        )[:5])

        return {
            "total_pages": total_pages,
            "successful": successful,
            "failed": failed,
            "blocked": self.blocked_urls,
            "speed": round(speed, 2),
            "elapsed_time": round(elapsed, 2),
            "status_codes": self.status_stats.copy(),
            "top_domains": top_domains
        }