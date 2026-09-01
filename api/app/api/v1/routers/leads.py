from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.db.session import get_db
from app.models.enums import LeadState
from app.models.user import User
from app.schemas.lead import LeadListResponse
from app.services.lead_service import LeadService

router = APIRouter(prefix="/api/v1/leads", tags=["leads"])


@router.get("", response_model=LeadListResponse)
async def list_leads(
    state: LeadState | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: AsyncSession = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> LeadListResponse:
    items, total = await LeadService(session).list_leads(state=state, limit=limit, offset=offset)
    return LeadListResponse(items=items, total=total, limit=limit, offset=offset)
