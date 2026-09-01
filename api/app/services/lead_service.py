from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import LeadState
from app.models.lead import Lead
from app.repositories.lead_repository import LeadRepository


class LeadService:
    def __init__(self, session: AsyncSession) -> None:
        self._leads = LeadRepository(session)

    async def list_leads(
        self, *, state: LeadState | None, limit: int, offset: int
    ) -> tuple[list[Lead], int]:
        return await self._leads.list_leads(state=state, limit=limit, offset=offset)
