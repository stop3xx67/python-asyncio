import pytest
import json
import csv
import aiosqlite

from datetime import datetime, UTC
from data_storage import JSONStorage, CSVStorage, SQLiteStorage


@pytest.fixture
def data():
    return {
        "url": "https://example.com",
        "title": "Test Page",
        "text": "Привет, мир!",
        "links": ["https://example.com/about"],
        "metadata": {"description": "Test description"},
        "crawled_at": datetime.now(UTC),
        "status_code": 200,
        "content_type": "text/html"
    }


@pytest.mark.asyncio
async def test_json_storage(tmp_path, data):
    file_path = tmp_path / "test.json"

    storage = JSONStorage(str(file_path))

    await storage.save(data)
    await storage.close()

    with open(file_path, encoding="utf-8") as file:
        result = json.load(file)

    assert len(result) == 1
    assert result[0]["url"] == data["url"]
    assert result[0]["title"] == data["title"]
    assert result[0]["text"] == data["text"]
    assert result[0]["crawled_at"] == data["crawled_at"].isoformat()


@pytest.mark.asyncio
async def test_jsonl_storage(tmp_path, data):
    file_path = tmp_path / "test.jsonl"

    storage = JSONStorage(str(file_path), jsonl=True)

    await storage.save(data)
    await storage.save(data)
    await storage.close()

    with open(file_path, encoding="utf-8") as file:
        lines = file.readlines()

    assert len(lines) == 2
    assert json.loads(lines[0])["url"] == data["url"]
    assert json.loads(lines[1])["title"] == data["title"]


@pytest.mark.asyncio
async def test_csv_storage(tmp_path, data):
    file_path = tmp_path / "test.csv"

    storage = CSVStorage(str(file_path))

    await storage.save(data)
    await storage.save(data)
    await storage.close()

    with open(file_path, encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        result = list(reader)

    assert len(result) == 2
    assert result[0]["url"] == data["url"]
    assert result[0]["title"] == data["title"]
    assert result[0]["text"] == data["text"]
    assert result[0]["status_code"] == "200"


@pytest.mark.asyncio
async def test_sqlite_storage(tmp_path, data):
    file_path = tmp_path / "test.db"

    storage = SQLiteStorage(str(file_path), batch_size=1)

    await storage.init_db()
    await storage.save(data)
    await storage.close()

    async with aiosqlite.connect(file_path) as db:
        cursor = await db.execute(
            "SELECT url, title, text, status_code FROM pages"
        )
        result = await cursor.fetchone()

    assert result is not None
    assert result[0] == data["url"]
    assert result[1] == data["title"]
    assert result[2] == data["text"]
    assert result[3] == data["status_code"]


@pytest.mark.asyncio
async def test_batch_insert(tmp_path, data):
    file_path = tmp_path / "test.db"

    storage = SQLiteStorage(str(file_path), batch_size=3)

    await storage.init_db()

    try:
        for i in range(5):
            page = data.copy()
            page["url"] = f"https://example.com/{i}"
            await storage.save(page)

        async with aiosqlite.connect(file_path) as db:
            cursor = await db.execute("SELECT COUNT(*) FROM pages")
            result = await cursor.fetchone()

        assert result[0] == 3
        assert len(storage.buffer) == 2

    finally:
        await storage.close()

    async with aiosqlite.connect(file_path) as db:
        cursor = await db.execute("SELECT COUNT(*) FROM pages")
        result = await cursor.fetchone()

    assert result[0] == 5


@pytest.mark.asyncio
async def test_storage_error(tmp_path, data):
    file_path = tmp_path / "missing_directory" / "test.jsonl"

    storage = JSONStorage(str(file_path), jsonl=True)

    with pytest.raises(FileNotFoundError):
        await storage.save(data)

    await storage.close()


@pytest.mark.asyncio
async def test_data_integrity(tmp_path, data):
    file_path = tmp_path / "test.db"

    storage = SQLiteStorage(str(file_path))

    await storage.init_db()
    await storage.save(data)
    await storage.close()

    async with aiosqlite.connect(file_path) as db:
        cursor = await db.execute(
            "SELECT links, metadata, crawled_at FROM pages"
        )
        result = await cursor.fetchone()

    assert result is not None
    assert json.loads(result[0]) == data["links"]
    assert json.loads(result[1]) == data["metadata"]
    assert datetime.fromisoformat(result[2]) == data["crawled_at"]