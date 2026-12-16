import asyncio
from aiohttp import web


async def handle(request):
    await asyncio.sleep(0.02)

    return web.Response(
        text="""
        <html>
            <head><title>Test page</title></head>
            <body>
                <h1>Test</h1>
                <p>Test content</p>
            </body>
        </html>
        """,
        content_type="text/html"
    )


app = web.Application()
app.router.add_get("/{page}", handle)


if __name__ == "__main__":
    web.run_app(
        app,
        host="127.0.0.1",
        port=8080,
        access_log=None
    )