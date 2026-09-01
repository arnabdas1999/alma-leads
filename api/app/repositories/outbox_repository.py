from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import OutboxStatus
from app.models.outbox_message import OutboxMessage


class OutboxRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def enqueue(
        self, *, template: str, to_email: str, payload: dict[str, Any], idempotency_key: str
    ) -> OutboxMessage:
        message = OutboxMessage(
            template=template,
            to_email=to_email,
            payload=payload,
            idempotency_key=idempotency_key,
        )
        self._session.add(message)
        await self._session.flush()
        return message

    async def claim_pending(self, *, batch_size: int) -> list[OutboxMessage]:
        """Locks up to `batch_size` PENDING or previously-FAILED (but not
        yet DEAD) rows for this transaction, skipping any already locked by
        a concurrent drain — safe to call from multiple requests at once."""
        stmt = (
            select(OutboxMessage)
            .where(OutboxMessage.status.in_([OutboxStatus.PENDING, OutboxStatus.FAILED]))
            .order_by(OutboxMessage.created_at.asc())
            .limit(batch_size)
            .with_for_update(skip_locked=True)
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())

    @staticmethod
    def mark_sent(message: OutboxMessage) -> None:
        message.status = OutboxStatus.SENT
        message.sent_at = datetime.now(UTC)

    @staticmethod
    def mark_failed(message: OutboxMessage, *, error: str, max_attempts: int) -> None:
        message.attempts += 1
        message.last_error = error[:2000]
        message.status = (
            OutboxStatus.DEAD if message.attempts >= max_attempts else OutboxStatus.FAILED
        )
