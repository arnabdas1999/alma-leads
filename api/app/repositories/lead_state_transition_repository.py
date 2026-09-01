import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import LeadState
from app.models.lead_state_transition import LeadStateTransition


class LeadStateTransitionRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        lead_id: uuid.UUID,
        from_state: LeadState | None,
        to_state: LeadState,
        actor_id: uuid.UUID | None = None,
        note: str | None = None,
    ) -> LeadStateTransition:
        transition = LeadStateTransition(
            lead_id=lead_id,
            from_state=from_state,
            to_state=to_state,
            actor_id=actor_id,
            note=note,
        )
        self._session.add(transition)
        await self._session.flush()
        return transition

    async def list_for_lead(self, lead_id: uuid.UUID) -> list[LeadStateTransition]:
        stmt = (
            select(LeadStateTransition)
            .where(LeadStateTransition.lead_id == lead_id)
            .order_by(LeadStateTransition.created_at.asc())
        )
        result = await self._session.execute(stmt)
        return list(result.scalars().all())
