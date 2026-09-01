import asyncio
import time

import structlog
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.email_provider import EmailProvider, get_email_provider
from app.db.session import get_sessionmaker
from app.repositories.outbox_repository import OutboxRepository
from app.services.email_renderer import render_email

logger = structlog.get_logger(__name__)

MAX_ATTEMPTS = 5
DRAIN_BATCH_SIZE = 50
# Real providers rate-limit sends per second (Mailtrap's free tier included).
# This is a process-wide throttle, not per-batch: two lead submissions close
# together each schedule their own BackgroundTask drain, and those run
# concurrently, so pacing only within one drain's loop isn't enough to keep
# the *combined* send rate under a provider's limit.
SEND_PACING_SECONDS = 1.0

_send_lock = asyncio.Lock()
_last_send_at: float | None = None


async def _throttled_send(provider: EmailProvider, **kwargs: str) -> None:
    global _last_send_at
    async with _send_lock:
        now = time.monotonic()
        if _last_send_at is not None:
            wait = SEND_PACING_SECONDS - (now - _last_send_at)
            if wait > 0:
                await asyncio.sleep(wait)
        _last_send_at = time.monotonic()
    await provider.send(**kwargs)


async def _drain_batch(session: AsyncSession, provider: EmailProvider) -> None:
    repo = OutboxRepository(session)
    messages = await repo.claim_pending(batch_size=DRAIN_BATCH_SIZE)

    for message in messages:
        try:
            subject, html_body, text_body = render_email(message.template, message.payload)
            await _throttled_send(
                provider,
                to_email=message.to_email,
                subject=subject,
                html_body=html_body,
                text_body=text_body,
            )
        except Exception as exc:  # any provider/render failure is a retry candidate
            repo.mark_failed(message, error=str(exc), max_attempts=MAX_ATTEMPTS)
            logger.warning(
                "outbox_send_failed",
                outbox_id=str(message.id),
                template=message.template,
                attempts=message.attempts,
                status=message.status.value,
                error=str(exc),
            )
        else:
            repo.mark_sent(message)


async def drain_outbox(
    *, session: AsyncSession | None = None, provider: EmailProvider | None = None
) -> None:
    """Runs as a FastAPI BackgroundTask after a request commits. Claims
    outstanding rows with FOR UPDATE SKIP LOCKED (safe if two drains
    overlap), sends each through the configured EmailProvider, and updates
    status/attempts/last_error. A row that fails after 5 attempts is
    marked DEAD and not retried again.

    `session`/`provider` are only ever passed explicitly by tests, so they
    can drain against the same rolled-back transaction and a fake
    provider; production always opens its own session and provider."""
    provider = provider or get_email_provider()

    if session is not None:
        await _drain_batch(session, provider)
        await session.commit()
        return

    sessionmaker = get_sessionmaker()
    async with sessionmaker() as new_session:
        async with new_session.begin():
            await _drain_batch(new_session, provider)
