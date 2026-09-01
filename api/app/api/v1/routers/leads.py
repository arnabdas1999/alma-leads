from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, Query, Request, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.db.session import get_db
from app.models.enums import LeadState
from app.models.user import User
from app.schemas.lead import LeadCreateResponse, LeadListResponse
from app.services.lead_service import LeadService
from app.services.lead_submission_service import LeadSubmissionService
from app.services.outbox_service import drain_outbox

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


@router.post("", response_model=LeadCreateResponse, status_code=201)
async def submit_lead(
    request: Request,
    background_tasks: BackgroundTasks,
    first_name: str = Form(...),
    last_name: str = Form(...),
    email: str = Form(...),
    # Honeypot: hidden from real users on the frontend (Step 7). Any
    # non-empty value here means the submitter is very likely a bot.
    website: str = Form(default=""),
    resume: UploadFile = File(...),
    session: AsyncSession = Depends(get_db),
) -> LeadCreateResponse:
    client_ip = request.client.host if request.client else "unknown"
    result = await LeadSubmissionService(session).submit(
        client_ip=client_ip,
        first_name=first_name,
        last_name=last_name,
        email=email,
        honeypot=website,
        resume=resume,
    )
    if not website:
        # Runs after the response is sent, using its own DB session — never
        # inside the request's transaction, and never for a honeypot hit
        # (nothing was queued for it).
        background_tasks.add_task(drain_outbox)
    return LeadCreateResponse(id=result.id, state=result.state)
