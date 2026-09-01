from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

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
