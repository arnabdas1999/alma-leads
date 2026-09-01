from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import LeadState
from app.models.lead import Lead


class LeadRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def list_leads(
        self, *, state: LeadState | None, limit: int, offset: int
    ) -> tuple[list[Lead], int]:
        stmt = select(Lead)
        count_stmt = select(func.count()).select_from(Lead)
        if state is not None:
            stmt = stmt.where(Lead.state == state)
            count_stmt = count_stmt.where(Lead.state == state)

        stmt = stmt.order_by(Lead.created_at.desc()).limit(limit).offset(offset)

        total = (await self._session.execute(count_stmt)).scalar_one()
        items = (await self._session.execute(stmt)).scalars().all()
        return list(items), total
