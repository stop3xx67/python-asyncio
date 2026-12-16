import asyncio
import argparse
import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path

from crawler import AdvancedCrawler
from data_storage import JSONStorage, CSVStorage, SQLiteStorage


Path("logs").mkdir(exist_ok=True)

file_handler = RotatingFileHandler(
    "logs/crawler.log",
    maxBytes=5 * 1024 * 1024,
    backupCount=3,
    encoding="utf-8"
)

console_handler = logging.StreamHandler()

file_handler.setLevel(logging.DEBUG)
console_handler.setLevel(logging.INFO)

logging.basicConfig(
    level=logging.DEBUG,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[file_handler, console_handler]
)


def parse_args():
    parser = argparse.ArgumentParser(
        description="Асинхронный веб-краулер"
    )

    parser.add_argument(
        "--urls",
        nargs="+",
        type=str,
        help="Стартовые URL"
    )

    parser.add_argument(
        "--max-pages",
        type=int,
        help="Максимальное количество страниц"
    )

    parser.add_argument(
        "--max-depth",
        type=int,
        help="Максимальная глубина обхода"
    )

    parser.add_argument(
        "--output",
        type=str,
        help="Файл для сохранения результатов"
    )

    parser.add_argument(
        "--config",
        type=str,
        default="config.json",
        help="Путь к конфигурационному файлу"
    )

    parser.add_argument(
        "--respect-robots",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Соблюдать правила robots.txt"
    )

    parser.add_argument(
        "--rate-limit",
        type=float,
        help="Количество запросов в секунду"
    )

    return parser.parse_args()


def load_config(args):
    with open(args.config, "r", encoding="utf-8") as f:
        config = json.load(f)

    if args.urls is not None:
        config["start_urls"] = args.urls

    if args.max_pages is not None:
        config["max_pages"] = args.max_pages

    if args.max_depth is not None:
        config["max_depth"] = args.max_depth

    if args.rate_limit is not None:
        config["requests_per_second"] = args.rate_limit

    if args.respect_robots is not None:
        config["respect_robots"] = args.respect_robots

    if args.output is not None:
        extension = Path(args.output).suffix.lower()

        formats = {
            ".json": "json",
            ".csv": "csv",
            ".db": "sqlite",
            ".sqlite": "sqlite"
        }

        if extension not in formats:
            raise ValueError("Неподдерживаемый формат файла")

        config["storage"] = {
            "type": formats[extension],
            "filename": args.output
        }

    return config


def create_storage(config):
    storage_config = config.get("storage")

    if not storage_config:
        return None

    storage_type = storage_config["type"]
    filename = storage_config["filename"]

    Path(filename).parent.mkdir(parents=True, exist_ok=True)

    if storage_type == "json":
        return JSONStorage(filename)

    elif storage_type == "csv":
        return CSVStorage(filename)

    elif storage_type == "sqlite":
        return SQLiteStorage(filename)

    else:
        raise ValueError("Неправильный тип хранилища")


async def main():
    args = parse_args()
    config = load_config(args)

    if not config.get("start_urls") and not config.get("sitemap_url"):
        raise ValueError("Не указаны стартовые URL или sitemap")

    if config.get("requests_per_second", 1.0) <= 0:
        raise ValueError("Скорость запросов должна быть больше нуля")

    if config.get("max_pages", 100) < 1:
        raise ValueError("Количество страниц должно быть больше нуля")

    if config.get("max_depth", 2) < 0:
        raise ValueError("Глубина не может быть отрицательной")

    stats_file = Path("stats.json")
    report_file = Path("report.html")

    paths = [
        Path(args.config).resolve(),
        stats_file.resolve(),
        report_file.resolve()
    ]

    if config.get("storage"):
        paths.append(Path(config["storage"]["filename"]).resolve())

    if len(paths) != len(set(paths)):
        raise ValueError("Пути к конфигу и выходным файлам должны различаться")

    storage = create_storage(config)

    crawler = AdvancedCrawler(
        max_concurrent=config.get("max_concurrent", 10),
        max_depth=config.get("max_depth", 2),
        requests_per_second=config.get("requests_per_second", 1.0),
        respect_robots=config.get("respect_robots", True),
        min_delay=config.get("min_delay", 0.0),
        max_retries=config.get("max_retries", 3),
        storage=storage
    )

    crawler.start_urls = config.get("start_urls") or []
    crawler.sitemap_url = config.get("sitemap_url")
    crawler.max_pages = config.get("max_pages", 100)
    crawler.same_domain_only = config.get("same_domain_only", False)
    crawler.exclude_patterns = config.get("exclude_patterns", [])
    crawler.include_patterns = config.get("include_patterns", [])

    try:
        await crawler.crawl()

        stats = crawler.get_stats()

        print("\n========== СТАТИСТИКА ==========")
        print(f"Всего страниц: {stats['total_pages']}")
        print(f"Успешно: {stats['successful']}")
        print(f"Ошибок: {stats['failed']}")
        print(f"Заблокировано: {stats['blocked']}")
        print(f"Скорость: {stats['speed']} стр/сек")
        print(f"Время работы: {stats['elapsed_time']} сек.")

        print("\n========== HTTP-СТАТУСЫ ==========")

        for status, count in stats["status_codes"].items():
            print(f"{status}: {count}")

        print("\n========== ТОП ДОМЕНОВ ==========")

        for domain, count in stats["top_domains"].items():
            print(f"{domain}: {count}")

        crawler.export_to_json("stats.json")
        crawler.export_to_html_report("report.html")

    finally:
        await crawler.close()

    print("\nРабота краулера завершена.")


if __name__ == "__main__":
    asyncio.run(main())