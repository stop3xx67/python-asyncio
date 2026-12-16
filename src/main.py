import asyncio
import logging
import json
import csv
import aiofiles
import aiosqlite

from datetime import datetime
from pathlib import Path
from crawler import AsyncCrawler
from data_storage import JSONStorage, CSVStorage, SQLiteStorage


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S"
)


async def main():
    output = Path("results") / datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    output.mkdir(parents=True, exist_ok=True)

    json_storage = JSONStorage(str(output / "results.json"))
    csv_storage = CSVStorage(str(output / "results.csv"))
    db_storage = SQLiteStorage(
        str(output / "crawler.db"),
        batch_size=5
    )

    crawler = AsyncCrawler(
        max_concurrent=5,
        max_depth=2,
        requests_per_second=2.0,
        respect_robots=True,
        storage=json_storage
    )

    urls = [
        "https://quotes.toscrape.com/"
    ]

    try:
        results = await crawler.crawl(
            start_urls=urls,
            max_pages=10,
            same_domain_only=True
        )

    finally:
        await crawler.close()

    await db_storage.init_db()

    try:
        for data in results.values():
            await csv_storage.save(data)
            await db_storage.save(data)

    finally:
        await csv_storage.close()
        await db_storage.close()

    print("\n========== СТАТИСТИКА ==========")
    print(f"Обработано страниц: {len(results)}")
    print(f"Ошибок: {len(crawler.failed_urls)}")
    print(f"Заблокировано: {crawler.blocked_urls}")
    print(f"Всего запросов: {crawler.total_requests}")
    print(f"Папка с результатами: {output}")

    print("\n========== ЧТЕНИЕ JSON ==========")

    async with aiofiles.open(
        output / "results.json", "r", encoding="utf-8"
    ) as file:
        content = await file.read()
        json_data = json.loads(content)

        print(f"Количество записей: {len(json_data)}")

        if json_data:
            print(f"Первая страница: {json_data[0]['url']}")

    print("\n========== ЧТЕНИЕ CSV ==========")

    if (output / "results.csv").exists():
        async with aiofiles.open(
            output / "results.csv",
            "r",
            encoding="utf-8",
            newline=""
        ) as file:
            content = await file.read()

        import io

        reader = csv.DictReader(io.StringIO(content))
        csv_data = list(reader)

        print(f"Количество записей: {len(csv_data)}")
    else:
        print("Количество записей: 0")

    print("\n========== ЧТЕНИЕ SQLITE ==========")

    async with aiosqlite.connect(output / "crawler.db") as db:
        async with db.execute(
            "SELECT COUNT(*) FROM pages"
        ) as cursor:
            row = await cursor.fetchone()

            print(f"Количество записей: {row[0]}")


if __name__ == "__main__":
    asyncio.run(main())