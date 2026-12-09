from datetime import UTC, datetime
from math import floor
from uuid import UUID

from sqlalchemy.dialects.postgresql import insert

from app.db import SessionLocal
from app.models import ApiRateLimit


class RateLimitExceeded(Exception):
    """Raised when a user exceeds an API request limit."""


def check_rate_limit(
    user_id: UUID,
    endpoint: str,
    limit: int,
    window_seconds: int = 3600,
) -> None:
    """
    Atomically check and increment a user's request counter.

    Uses a dedicated database session so committing the rate-limit counter
    cannot commit unrelated changes from an API request's database session.
    Raises RateLimitExceeded when the configured limit is reached.
    """

    if limit < 1 or window_seconds < 1:
        raise ValueError("Rate limit and window must be positive.")

    if not endpoint or len(endpoint) > 100:
        raise ValueError("Endpoint must contain 1–100 characters.")

    now = datetime.now(UTC)
    window_timestamp = floor(now.timestamp() / window_seconds) * window_seconds
    window_start = datetime.fromtimestamp(window_timestamp, tz=UTC)

    statement = (
        insert(ApiRateLimit)
        .values(
            user_id=user_id,
            endpoint=endpoint,
            window_start=window_start,
            request_count=1,
        )
        .on_conflict_do_update(
            index_elements=[
                ApiRateLimit.user_id,
                ApiRateLimit.endpoint,
                ApiRateLimit.window_start,
            ],
            set_={
                "request_count": ApiRateLimit.request_count + 1,
            },
            where=ApiRateLimit.request_count < limit,
        )
        .returning(ApiRateLimit.id)
    )

    # SessionLocal.begin() commits on success, rolls back on error,
    # and closes this dedicated session when the context exits.
    with SessionLocal.begin() as db:
        result = db.execute(statement)
        accepted = result.scalar_one_or_none() is not None

        if not accepted:
            raise RateLimitExceeded(
                f"Request limit reached for {endpoint}. Try again later."
            )
