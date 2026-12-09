
import re
import time
from collections.abc import Callable
from functools import lru_cache

from groq import Groq, RateLimitError

from app.config import get_settings

MAX_RETRIES = 1
DEFAULT_RETRY_DELAY_SECONDS = 5
MAX_AUTOMATIC_RETRY_DELAY_SECONDS = 30


@lru_cache
def get_groq_client() -> Groq:
    """
    Create and reuse a Groq API client.
    """
    settings = get_settings()

    return Groq(
        api_key=settings.GROQ_API_KEY.get_secret_value(),
        max_retries=0,
    )


def _get_retry_delay(error: RateLimitError) -> float:
    """
    Determine how long to wait before retrying a rate-limited request.
    Prefer Groq's Retry-After header, then inspect its error message.
    """
    response = getattr(error, "response", None)
    headers = getattr(response, "headers", {}) or {}

    retry_after = headers.get("retry-after")

    if retry_after is not None:
        try:
            return max(0.0, float(retry_after))
        except (TypeError, ValueError):
            pass

    match = re.search(
        r"try again in\s+(\d+(?:\.\d+)?)\s*s",
        str(error),
        re.IGNORECASE,
    )

    if match:
        return float(match.group(1))

    return DEFAULT_RETRY_DELAY_SECONDS


def call_with_rate_limit_retry[T](operation: Callable[[], T]) -> T:
    """
    Retry a Groq operation once after respecting its rate-limit wait time.
    """
    for attempt in range(MAX_RETRIES + 1):
        try:
            return operation()

        except RateLimitError as error:
            if attempt == MAX_RETRIES:
                raise

            delay = _get_retry_delay(error)

            if delay > MAX_AUTOMATIC_RETRY_DELAY_SECONDS:
                raise

            print(
                f"Groq rate limit reached. "
                f"Retrying in {delay:.2f} seconds."
            )

            time.sleep(delay)

    raise RuntimeError("Groq operation failed unexpectedly.")
