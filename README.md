# Асинхронный веб-краулер — Day 5

Асинхронный веб-краулер на Python для конкурентной загрузки HTML-страниц, автоматического обхода сайтов, извлечения структурированных данных и обработки ошибок с использованием гибких стратегий повторных попыток.

## Функциональность

### День 1 — асинхронная загрузка

- Асинхронные HTTP-запросы с использованием aiohttp и asyncio.
- Конкурентная загрузка нескольких страниц.
- Ограничение количества одновременных запросов.
- Обработка HTTP-ошибок, сетевых ошибок и тайм-аутов.
- Логирование запросов.
- Закрытие HTTP-сессии.

### День 2 — парсинг HTML

- Парсинг HTML с помощью BeautifulSoup.
- Извлечение текста и ссылок.
- Извлечение метаданных: title, description, keywords, author.
- Преобразование относительных ссылок в абсолютные.
- Валидация HTTP/HTTPS URL.
- Извлечение изображений, заголовков, таблиц и списков.
- Обработка ошибок парсинга.
- Возврат частичных результатов при ошибках извлечения отдельных элементов.

### День 3 — автоматический обход сайтов

- Приоритетная очередь на основе asyncio.PriorityQueue.
- Глобальное ограничение конкурентности.
- Отдельные семафоры для каждого домена.
- Автоматическое обнаружение новых ссылок.
- Конкурентная обработка страниц через asyncio.gather().
- Ограничение глубины обхода.
- Ограничение количества обрабатываемых страниц.
- Защита от повторной обработки URL.
- Фильтрация ссылок по доменам.
- Поддержка разрешённых и запрещённых шаблонов URL.
- Хранение посещённых страниц, результатов парсинга и ошибок.
- Логирование прогресса обхода.
- Сохранение результатов в JSON.

### День 4 — ограничение скорости и соблюдение правил сайтов

- Реализация RateLimiter.
- Ограничение частоты запросов для отдельных доменов.
- Поддержка глобального ограничения частоты запросов.
- Синхронизация через asyncio.Lock.
- Измерение интервалов через time.monotonic().
- Поддержка минимальной задержки между запросами.
- Добавление случайной задержки (jitter).
- Загрузка, парсинг и кэширование robots.txt.
- Проверка разрешений на обход страниц.
- Поддержка директивы Crawl-delay.
- Настраиваемый User-Agent.
- Блокировка запрещённых URL.
- Использование общего RateLimiter для загрузки страниц и robots.txt.
- Сбор статистики HTTP-запросов.

### День 5 — обработка ошибок и Retry Strategy

- Реализация отдельного класса RetryStrategy.
- Автоматическое повторное выполнение асинхронных операций.
- Настраиваемое количество повторных попыток.
- Экспоненциальный Backoff.
- Классификация ошибок с помощью собственных исключений.
- Индивидуальные стратегии повторов для разных типов ошибок.
- Повторные запросы при временных HTTP-ошибках.
- Повторные запросы при сетевых ошибках.
- Отсутствие повторов при постоянных ошибках.
- Настраиваемые тайм-ауты подключения, чтения и общего выполнения запроса.
- Механизм увеличения тайм-аутов при повторных попытках.
- Обработка ошибок парсинга через ParseError.
- Логирование попыток, ошибок и задержек перед повторными запросами.
- Подсчёт ошибок по типам.
- Подсчёт успешных повторных операций.
- Хранение URL с постоянными ошибками.
- Сохранение отчёта об ошибках в error_report.json.

## Стек технологий

- Python 3.12
- asyncio
- aiohttp
- BeautifulSoup4
- urllib.parse
- urllib.robotparser
- logging
- time
- random
- json
- pytest
- pytest-asyncio

## Структура проекта

```text
python-asyncio/
├── src/
│   ├── crawler.py
│   ├── htmlparser.py
│   ├── crawler_queue.py
│   ├── semaphore_manager.py
│   ├── ratelimiter.py
│   ├── robot_parser.py
│   ├── retry_strategy.py
│   ├── exceptions.py
│   └── main.py
├── tests/
│   ├── test_crawler.py
│   ├── test_htmlparser.py
│   ├── test_crawler_queue.py
│   ├── test_ratelimiter.py
│   ├── test_robot_parser.py
│   ├── test_robots_integration.py
│   └── test_retry_strategy.py
├── requirements.txt
├── pytest.ini
└── README.md
```

## Архитектура

| Компонент | Ответственность |
|---|---|
| AsyncCrawler | Загрузка страниц, управление обходом и интеграция компонентов |
| HTMLParser | Парсинг HTML и извлечение структурированных данных |
| CrawlerQueue | Управление приоритетной очередью URL |
| SemaphoreManager | Управление конкурентностью запросов |
| RateLimiter | Ограничение частоты запросов |
| RobotsParser | Загрузка и проверка правил robots.txt |
| RetryStrategy | Управление повторными попытками и статистикой ошибок |
| exceptions.py | Собственные классы исключений |

### Pipeline загрузки страницы

```text
URL
 │
 ▼
AsyncCrawler
 │
 ▼
RobotsParser
 │
 ▼
RetryStrategy
 │
 ▼
SemaphoreManager
 │
 ▼
RateLimiter
 │
 ▼
HTTP Request
 │
 ├── Success ────────► HTMLParser (при fetch_and_parse)
 │
 ├── TransientError ─► Retry + Backoff
 │
 ├── NetworkError ───► Retry + Backoff
 │
 └── PermanentError ─► Failed URLs
```

## Классификация ошибок

| Исключение | Описание | Повтор |
|---|---|---|
| TransientError | Временные HTTP-ошибки и тайм-ауты | Да |
| NetworkError | Ошибки сетевого подключения | Да |
| PermanentError | Постоянные HTTP-ошибки | Нет |
| ParseError | Ошибки парсинга HTML | Нет |

### Обработка HTTP-статусов

| HTTP-статус | Поведение |
|---|---|
| 200 | Успешная загрузка |
| 401 | PermanentError |
| 403 | PermanentError |
| 404 | PermanentError |
| 429 | TransientError, повтор с задержкой |
| 500 | TransientError |
| 502 | TransientError |
| 503 | TransientError |
| 504 | TransientError |

## Retry Strategy

RetryStrategy принимает асинхронную функцию и выполняет её повторно при возникновении разрешённых типов исключений.

Основные параметры:

- max_retries — максимальное количество повторных попыток.
- backoff_factor — коэффициент экспоненциального увеличения задержки.
- retry_on — список исключений, при которых разрешены повторы.

Расчёт задержки:

```python
delay = backoff_factor ** attempt
```

При стандартных настройках:

```python
max_retries = 3
backoff_factor = 2.0
```

Поведение:

```text
Attempt 1
    ↓
Wait 1 second
    ↓
Attempt 2
    ↓
Wait 2 seconds
    ↓
Attempt 3
    ↓
Wait 4 seconds
    ↓
Attempt 4
    ↓
Retry limit exceeded
```

Каждая повторная попытка проходит через SemaphoreManager и RateLimiter.

Семафор освобождается перед ожиданием следующей попытки.

## Настройки AsyncCrawler

| Параметр | Назначение |
|---|---|
| max_concurrent | Максимальное количество одновременных запросов |
| max_depth | Максимальная глубина обхода |
| requests_per_second | Ограничение частоты запросов |
| respect_robots | Проверка правил robots.txt |
| min_delay | Минимальная задержка между запросами |
| jitter | Случайная дополнительная задержка |
| max_retries | Максимальное количество повторных попыток |
| backoff_factor | Коэффициент экспоненциального Backoff |
| user_agent | User-Agent краулера |
| total | Общий тайм-аут запроса |
| connect | Тайм-аут подключения |
| sock_read | Тайм-аут чтения данных |

## Установка

```bash
git clone https://github.com/stop3xx67/python-asyncio.git
cd python-asyncio
pip install -r requirements.txt
```

## Запуск

Из корневой директории проекта:

```bash
python src/main.py
```

Демонстрация Day 5 выполняет запросы к страницам с HTTP-статусами 200, 503 и 404, выводит логи повторных попыток и сохраняет статистику ошибок в JSON-файл.

## Пример использования

```python
import asyncio
import json
import logging

from crawler import AsyncCrawler


async def main():
    logging.basicConfig(level=logging.INFO)

    crawler = AsyncCrawler(
        max_concurrent=5,
        max_retries=3,
        backoff_factor=2.0,
        respect_robots=False
    )

    urls = [
        "https://httpbin.org/status/200",
        "https://httpbin.org/status/503",
        "https://httpbin.org/status/404"
    ]

    try:
        await crawler.fetch_urls(urls)

        stats = crawler.get_error_stats()

        print(stats)

        with open(
            "error_report.json",
            "w",
            encoding="utf-8"
        ) as f:
            json.dump(
                stats,
                f,
                ensure_ascii=False,
                indent=4
            )

    finally:
        await crawler.close()


if __name__ == "__main__":
    asyncio.run(main())
```

Проверка robots.txt отключена только для демонстрации обработки HTTP-статусов.

## Статистика запросов

Для получения статистики используется метод:

```python
crawler.get_request_stats()
```

Доступные показатели:

- Общее количество попыток загрузки страниц.
- Средняя частота запросов.
- Средний интервал между запросами.
- Количество URL, заблокированных правилами robots.txt.

## Статистика ошибок

Для получения статистики ошибок используется метод:

```python
crawler.get_error_stats()
```

Пример результата демонстрационного запуска:

```json
{
    "total": 5,
    "errors_by_type": {
        "TransientError": 4,
        "PermanentError": 1
    },
    "successful_retries": 0,
    "permanent_errors": [
        "https://httpbin.org/status/404"
    ],
    "failed_urls": {
        "https://httpbin.org/status/404": "Ошибка 404 при запросе https://httpbin.org/status/404",
        "https://httpbin.org/status/503": "Ошибка 503 при запросе https://httpbin.org/status/503"
    }
}
```

| Метрика | Описание |
|---|---|
| total | Общее количество зарегистрированных ошибок |
| errors_by_type | Количество ошибок каждого типа |
| successful_retries | Количество операций, успешно завершённых после повторной попытки |
| permanent_errors | Список URL с постоянными ошибками |
| failed_urls | URL, завершившиеся ошибкой, и описание причины |

Повторные неудачные попытки учитываются как отдельные ошибки.

## Логирование

Пример логов при временной HTTP-ошибке:

```text
INFO:retry_strategy:Попытка 1/4
WARNING:retry_strategy:Ошибка TransientError: Ошибка 503
INFO:retry_strategy:Следующая попытка через 1.00 сек.

INFO:retry_strategy:Попытка 2/4
WARNING:retry_strategy:Ошибка TransientError: Ошибка 503
INFO:retry_strategy:Следующая попытка через 2.00 сек.

INFO:retry_strategy:Попытка 3/4
WARNING:retry_strategy:Ошибка TransientError: Ошибка 503
INFO:retry_strategy:Следующая попытка через 4.00 сек.

INFO:retry_strategy:Попытка 4/4
ERROR:retry_strategy:Лимит повторных попыток исчерпан
```

## Тестирование

Запуск всех тестов:

```bash
pytest -v
```

Запуск тестов RetryStrategy:

```bash
pytest tests/test_retry_strategy.py -v
```

Тестами покрываются:

- Асинхронная загрузка страниц.
- Парсинг HTML.
- Извлечение и преобразование ссылок.
- Работа приоритетной очереди.
- Ограничение глубины обхода.
- Фильтрация URL.
- Защита от повторной обработки страниц.
- Ограничение частоты запросов.
- Работа RateLimiter для разных доменов.
- Минимальные задержки и jitter.
- Проверка правил robots.txt.
- Обработка Crawl-delay.
- Блокировка запрещённых URL.
- Повторные запросы при HTTP 503.
- Отсутствие повторов при HTTP 404.
- Корректность статистики ошибок.

Результаты тестирования:

- Day 4: 24 теста успешно пройдены.
- Day 5: 3 новых интеграционных теста успешно пройдены.

Интеграционные тесты используют реальные HTTP-запросы и требуют подключения к интернету.

## Ограничения текущей реализации

- Среднее время повторной попытки пока не рассчитывается.
- Circuit Breaker не реализован.
- Увеличение тайм-аутов и точность Backoff требуют отдельного автоматизированного тестирования.
- Успешное восстановление после временной ошибки требует отдельного теста.
- При конкурентных обращениях к домену с пустым кэшем возможны повторные загрузки robots.txt.
- При временной ошибке загрузки robots.txt обход запрещается для текущего запроса, а ошибка не сохраняется в кэше.

## Статус разработки

- [x] Day 1 — Асинхронные HTTP-запросы
- [x] Day 2 — Парсинг HTML
- [x] Day 3 — Автоматический обход сайтов
- [x] Day 4 — Rate Limiting и robots.txt
- [x] Day 5 — Retry Strategy и основная обработка ошибок