import asyncio
from bs4 import BeautifulSoup
from urllib.parse import urlparse



class SitemapParser():
    def __init__(self, fetch_url):
        self.fetch_url = fetch_url
        self.visited_urls = set()


    async def fetch_sitemap(self, sitemap_url: str) -> list[str]:

        if sitemap_url in self.visited_urls:
            return []

        self.visited_urls.add(sitemap_url)

        res = await self.fetch_url(sitemap_url)

        if not res:
            return []   

        soup = BeautifulSoup(res, 'xml')
        root = soup.find()

        if root is None:
            return []

        links = []

        if root.name == 'urlset':

            elements = root.select('url > loc')

            for element in elements:
                link = element.get_text(strip=True)
                parsed = urlparse(link)

                if parsed.scheme in ('http', 'https') and parsed.hostname:
                    links.append(link)

        elif root.name == 'sitemapindex':

            elements = root.select('sitemap > loc')

            for element in elements:
                link = element.get_text(strip=True)
                parsed = urlparse(link)

                if parsed.scheme in ('http', 'https') and parsed.hostname:
                    nested_links = await self.fetch_sitemap(link)
                    links.extend(nested_links)

        return links

