from app.models.enums import OutboxStatus
from app.repositories.outbox_repository import OutboxRepository
from app.services.outbox_service import MAX_ATTEMPTS, drain_outbox
from tests.fakes import AlwaysFailingEmailProvider


async def test_outbox_marks_dead_after_max_attempts(db_session):
    message = await OutboxRepository(db_session).enqueue(
        template="lead.prospect_confirmation",
        to_email="doomed@example.com",
        payload={"lead_id": "test", "first_name": "Jane"},
        idempotency_key="test:dead-letter",
    )
    await db_session.commit()

    provider = AlwaysFailingEmailProvider()
    for _ in range(MAX_ATTEMPTS):
        await drain_outbox(session=db_session, provider=provider)

    await db_session.refresh(message)
    assert message.status == OutboxStatus.DEAD
    assert message.attempts == MAX_ATTEMPTS

    # A further drain must not touch it again.
    await drain_outbox(session=db_session, provider=provider)
    await db_session.refresh(message)
    assert message.attempts == MAX_ATTEMPTS
