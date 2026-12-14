from exceptions import TransientError, PermanentError, NetworkError, ParseError
import asyncio
import logging


class RetryStrategy():
    def __init__(self, max_retries: int = 3, backoff_factor: float = 2.0, retry_on: list = None):
        self.max_retries = max_retries
        self.backoff_factor = backoff_factor

        if retry_on is None:
            self.retry_on = [TransientError, NetworkError]
        else:
            self.retry_on = retry_on

        self.retry_config = {
            TransientError: {
                "max_retries": self.max_retries,
                "backoff_factor": self.backoff_factor
            },
            NetworkError: {
                "max_retries": min(2, self.max_retries),
                "backoff_factor": self.backoff_factor * 1.5
            },
            PermanentError: {
                "max_retries": 0,
                "backoff_factor": 0.0
            },
            ParseError: {
                "max_retries": 0,
                "backoff_factor": 0.0
            }
        }

        self.logging = logging.getLogger(__name__)

        self.errors_by_type = dict()
        self.successful_retries = 0

        
    async def execute_with_retry(self, coro, *args, pass_attempt: bool = False, **kwargs):

        for attempt in range(self.max_retries + 1):

            self.logging.info(
                f"Попытка {attempt + 1}/{self.max_retries + 1}"
            )

            try:
                if pass_attempt:
                    result = await coro(attempt=attempt, *args, **kwargs)
                else:
                    result = await coro(*args, **kwargs)

                self.logging.info("Операция выполнена успешно")

                if attempt > 0:
                    self.successful_retries += 1

                return result

            except tuple(self.retry_on) as e:

                self.errors_by_type[type(e).__name__] = self.errors_by_type.get(type(e).__name__, 0) + 1

                self.logging.warning(
                    f"Ошибка {type(e).__name__}: {e}"
                )

                if attempt < self.retry_config[type(e)]["max_retries"]:

                    backoff = self.retry_config[type(e)]["backoff_factor"] ** attempt

                    self.logging.info(
                        f"Следующая попытка через {backoff:.2f} сек."
                    )

                    await asyncio.sleep(backoff)
                    continue

                self.logging.error("Лимит повторных попыток исчерпан")
                raise

            except Exception as e:
                self.errors_by_type[type(e).__name__] = self.errors_by_type.get(type(e).__name__, 0) + 1

                self.logging.error(
                    f"Ошибка без повтора: {type(e).__name__}: {e}"
                )
                raise


    def get_error_stats(self):
        return {
            "total": sum(self.errors_by_type.values()),
            "errors_by_type": self.errors_by_type,
            "successful_retries": self.successful_retries
            }
