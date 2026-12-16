import pytest
import json
from aiohttp import web
from aiohttp.test_utils import TestServer
from crawler import AdvancedCrawler


async def sitemap_handler(request):
    base_url = f"http://{request.host}"

    xml = f"""
    <urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
        <url>
            <loc>{base_url}/page1</loc>
        </url>
        <url>
            <loc>{base_url}/page2</loc>
        </url>
    </urlset>
    """

    return web.Response(text=xml, content_type="application/xml")


async def sitemap_index_handler(request):
    base_url = f"http://{request.host}"

    xml = f"""
    <sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
        <sitemap>
            <loc>{base_url}/sitemap.xml</loc>
        </sitemap>
    </sitemapindex>
    """

    return web.Response(text=xml, content_type="application/xml")


async def page_handler(request):
    return web.Response(
        text="<html><body><h1>Test page</h1></body></html>",
        content_type="text/html"
    )


@pytest.mark.asyncio
async def test_sitemap_crawl(tmp_path):
    app = web.Application()

    app.router.add_get("/sitemap.xml", sitemap_handler)
    app.router.add_get("/index.xml", sitemap_index_handler)
    app.router.add_get("/page1", page_handler)
    app.router.add_get("/page2", page_handler)

    async with TestServer(app) as server:

        config = {
            "start_urls": [],
            "sitemap_url": str(server.make_url("/index.xml")),
            "max_pages": 10,
            "max_depth": 1,
            "requests_per_second": 100,
            "respect_robots": False
        }

        config_path = tmp_path / "config.json"

        config_path.write_text(
            json.dumps(config),
            encoding="utf-8"
        )

        crawler = AdvancedCrawler.from_config(str(config_path))

        try:
            results = await crawler.crawl()

            assert len(results) == 2
            assert str(server.make_url("/page1")) in results
            assert str(server.make_url("/page2")) in results

        finally:
            await crawler.close()