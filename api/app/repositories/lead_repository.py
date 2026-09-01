import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import LeadState
from app.models.lead import Lead


class LeadRepository:
    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def create(
        self,
        *,
        id: uuid.UUID,
        first_name: str,
        last_name: str,
        email: str,
        resume_key: str,
        resume_filename: str,
        resume_content_type: str,
        resume_size_bytes: int,
        resume_sha256: str,
    ) -> Lead:
        lead = Lead(
            id=id,
            first_name=first_name,
            last_name=last_name,
            email=email,
            state=LeadState.PENDING,
            resume_key=resume_key,
            resume_filename=resume_filename,
            resume_content_type=resume_content_type,
            resume_size_bytes=resume_size_bytes,
            resume_sha256=resume_sha256,
        )
        self._session.add(lead)
        await self._session.flush()
        return lead

    async def get_by_id(self, lead_id: uuid.UUID) -> Lead | None:
        return await self._session.get(Lead, lead_id)

    async def get_by_id_for_update(self, lead_id: uuid.UUID) -> Lead | None:
        stmt = select(Lead).where(Lead.id == lead_id).with_for_update()
        result = await self._session.execute(stmt)
        return result.scalar_one_or_none()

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
