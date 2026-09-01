import structlog

from app.core.email_provider import get_email_provider
from app.db.session import get_sessionmaker
from app.repositories.outbox_repository import OutboxRepository
from app.services.email_renderer import render_email

logger = structlog.get_logger(__name__)

MAX_ATTEMPTS = 5
DRAIN_BATCH_SIZE = 50


async def drain_outbox() -> None:
    """Runs as a FastAPI BackgroundTask after a request commits. Claims
    outstanding rows with FOR UPDATE SKIP LOCKED (safe if two drains
    overlap), sends each through the configured EmailProvider, and updates
    status/attempts/last_error. A row that fails after 5 attempts is
    marked DEAD and not retried again."""
    sessionmaker = get_sessionmaker()
    provider = get_email_provider()

    async with sessionmaker() as session:
        async with session.begin():
            repo = OutboxRepository(session)
            messages = await repo.claim_pending(batch_size=DRAIN_BATCH_SIZE)

            for message in messages:
                try:
                    subject, html_body, text_body = render_email(message.template, message.payload)
                    await provider.send(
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
