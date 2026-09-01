import uuid
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.errors import Conflict, NotFound
from app.core.state_machine import allowed_targets, is_allowed_transition
from app.models.enums import LeadState
from app.models.lead import Lead
from app.repositories.lead_repository import LeadRepository
from app.repositories.lead_state_transition_repository import LeadStateTransitionRepository
from app.schemas.lead import LeadDetail, LeadTransitionOut


class LeadService:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._leads = LeadRepository(session)
        self._transitions = LeadStateTransitionRepository(session)

    async def list_leads(
        self, *, state: LeadState | None, limit: int, offset: int
    ) -> tuple[list[Lead], int]:
        return await self._leads.list_leads(state=state, limit=limit, offset=offset)

    async def get_lead(self, lead_id: uuid.UUID) -> Lead:
        lead = await self._leads.get_by_id(lead_id)
        if lead is None:
            raise NotFound("Lead not found.")
        return lead

    async def get_lead_detail(self, lead_id: uuid.UUID) -> LeadDetail:
        lead = await self.get_lead(lead_id)
        transitions = await self._transitions.list_for_lead(lead_id)
        return self._to_detail(lead, transitions)

    async def transition_state(
        self,
        *,
        lead_id: uuid.UUID,
        to_state: LeadState,
        actor_id: uuid.UUID,
        note: str | None,
    ) -> LeadDetail:
        lead = await self._leads.get_by_id_for_update(lead_id)
        if lead is None:
            raise NotFound("Lead not found.")

        if not is_allowed_transition(lead.state, to_state):
            allowed = sorted(target.value for target in allowed_targets(lead.state))
            raise Conflict(
                f"Cannot transition a lead from {lead.state.value} to {to_state.value}.",
                allowed_targets=allowed,
            )

        from_state = lead.state
        lead.state = to_state
        if to_state == LeadState.REACHED_OUT:
            lead.first_contacted_at = datetime.now(UTC)

        await self._transitions.create(
            lead_id=lead.id,
            from_state=from_state,
            to_state=to_state,
            actor_id=actor_id,
            note=note,
        )
        await self._session.commit()

        transitions = await self._transitions.list_for_lead(lead.id)
        return self._to_detail(lead, transitions)

    @staticmethod
    def _to_detail(lead: Lead, transitions: list) -> LeadDetail:
        return LeadDetail(
            id=lead.id,
            first_name=lead.first_name,
            last_name=lead.last_name,
            email=lead.email,
            state=lead.state,
            resume_filename=lead.resume_filename,
            resume_content_type=lead.resume_content_type,
            resume_size_bytes=lead.resume_size_bytes,
            first_contacted_at=lead.first_contacted_at,
            created_at=lead.created_at,
            updated_at=lead.updated_at,
            transitions=[LeadTransitionOut.model_validate(t) for t in transitions],
        )
