from abc import ABC, abstractmethod
import aiofiles
import json
import asyncio
import csv
import io
import aiosqlite
from retry_strategy import RetryStrategy
import sqlite3
from exceptions import TransientError
from datetime import datetime



class DataStorage(ABC):
    def __init__(
        self,
        file_path: str,
        encoding: str = 'utf-8',
        lock: asyncio.Lock | None = None
    ):
        self.file_path = file_path
        self.encoding = encoding
        self.lock = lock if lock is not None else asyncio.Lock()
        self.retry_strategy = RetryStrategy()


    @abstractmethod
    async def save(self, data: dict) -> None:
        pass

    @abstractmethod
    async def close(self) -> None:
        pass


    async def _write_file(self, content: str, mode: str):
        try:
            async with aiofiles.open(
                self.file_path,
                mode,
                encoding=self.encoding
                ) as file:

                    await file.write(content)

        except OSError as e:

            if isinstance(e, (BlockingIOError, TimeoutError)):
                raise TransientError(e)
                
            else:
                raise



class JSONStorage(DataStorage):
    def __init__(self, file_path: str, jsonl: bool = False):
        super().__init__(file_path)
        self.jsonl = jsonl
        self.buffer = list()
        

    async def save(self, data: dict):
        async with self.lock:
            data = data.copy()

            if isinstance(data.get("crawled_at"), datetime):
                data["crawled_at"] = data["crawled_at"].isoformat()

            if self.jsonl:
                content = json.dumps(
                    data,
                    ensure_ascii=False
                ) + '\n'

                await self.retry_strategy.execute_with_retry(
                    self._write_file, content, 'a'
                )

            else:
                self.buffer.append(data)


    async def close(self):
        if not self.jsonl:
            async with self.lock:
                content = json.dumps(
                        self.buffer,
                        ensure_ascii=False,
                        indent=4
                        )

                await self.retry_strategy.execute_with_retry(
                    self._write_file,
                    content,
                    'w'
                    )



class CSVStorage(DataStorage):
    def __init__(self, file_path: str):
        super().__init__(file_path)
        self.columns = None
        self.header_written = False


    async def save(self, data: dict) -> None:
        async with self.lock:

            if self.columns is None:
                self.columns = list(data.keys())

            buffer = io.StringIO()
            writer = csv.DictWriter(buffer, fieldnames=self.columns)

            if not self.header_written:
                writer.writeheader()

            writer.writerow(data)

            await self.retry_strategy.execute_with_retry(
                self._write_file,
                buffer.getvalue(),
                'a'
                )

            self.header_written = True


    async def close(self) -> None:
        pass


class SQLiteStorage(DataStorage):
    def __init__(self, file_path: str = None, encoding: str = 'utf-8', batch_size: int = 100):
        super().__init__(file_path, encoding)
        self.buffer = list()
        self.batch_size = batch_size


    async def init_db(self):
        self.connection = await aiosqlite.connect(self.file_path)
        await self.connection.execute("""
            CREATE TABLE IF NOT EXISTS pages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT,
                title TEXT,
                text TEXT,
                links TEXT,
                metadata TEXT,
                crawled_at TEXT,
                status_code INTEGER,
                content_type TEXT
            )
            """)

        await self.connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_pages_url
            ON pages(url)
            """)
        
        await self.connection.commit()


    async def save(self, data: dict) -> None:
        async with self.lock:

            self.buffer.append((
                        data["url"],
                        data["title"],
                        data["text"],
                        json.dumps(data["links"], ensure_ascii=False),
                        json.dumps(data["metadata"], ensure_ascii=False),
                        data["crawled_at"].isoformat(),
                        data["status_code"],
                        data["content_type"]
                    ))

            if len(self.buffer) >= self.batch_size:
                await self._flush()


    async def close(self) -> None:
        await self._flush()
        await self.connection.close()


    async def _flush(self):
        if self.buffer:
            await self.retry_strategy.execute_with_retry(self._write_batch)
            self.buffer.clear()
            

    async def _write_batch(self):
        try:
            await self.connection.executemany("""
                        INSERT INTO pages (
                            url,
                            title,
                            text,
                            links,
                            metadata,
                            crawled_at,
                            status_code,
                            content_type
                        )
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, (
                        self.buffer
                    )
                )

            await self.connection.commit()        
        except Exception as e:
            await self.connection.rollback()

            if isinstance(e, sqlite3.OperationalError) and getattr(e, "sqlite_errorcode", None) == sqlite3.SQLITE_BUSY:
                raise TransientError(e)
            
            raise

                

        
        

        




