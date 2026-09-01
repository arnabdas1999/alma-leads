import asyncio
import uuid
from collections.abc import AsyncIterator
from typing import BinaryIO
from urllib.parse import quote

from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    Query,
    Request,
    UploadFile,
)
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.core.storage import StorageBackend, get_storage_backend
from app.db.session import get_db
from app.models.enums import LeadState
from app.models.user import User
from app.schemas.lead import (
    LeadCreateResponse,
    LeadDetail,
    LeadListResponse,
    LeadStateUpdateRequest,
)
from app.services.lead_service import LeadService
from app.services.lead_submission_service import LeadSubmissionService
from app.services.outbox_service import drain_outbox

router = APIRouter(prefix="/api/v1/leads", tags=["leads"])

_STREAM_CHUNK_SIZE = 64 * 1024


async def _iter_file(file_obj: BinaryIO) -> AsyncIterator[bytes]:
    try:
        while True:
            chunk = await asyncio.to_thread(file_obj.read, _STREAM_CHUNK_SIZE)
            if not chunk:
                break
            yield chunk
    finally:
        await asyncio.to_thread(file_obj.close)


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
    storage: StorageBackend = Depends(get_storage_backend),
) -> LeadCreateResponse:
    client_ip = request.client.host if request.client else "unknown"
    result = await LeadSubmissionService(session, storage=storage).submit(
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


@router.get("/{lead_id}", response_model=LeadDetail)
async def get_lead(
    lead_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    _current_user: User = Depends(get_current_user),
) -> LeadDetail:
    return await LeadService(session).get_lead_detail(lead_id)


@router.patch("/{lead_id}/state", response_model=LeadDetail)
async def update_lead_state(
    lead_id: uuid.UUID,
    payload: LeadStateUpdateRequest,
    session: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> LeadDetail:
    return await LeadService(session).transition_state(
        lead_id=lead_id,
        to_state=payload.to_state,
        actor_id=current_user.id,
        note=payload.note,
    )


@router.get("/{lead_id}/resume")
async def download_resume(
    lead_id: uuid.UUID,
    session: AsyncSession = Depends(get_db),
    storage: StorageBackend = Depends(get_storage_backend),
    _current_user: User = Depends(get_current_user),
) -> StreamingResponse:
    lead = await LeadService(session).get_lead(lead_id)
    file_obj = await storage.open_read(lead.resume_key)

    ascii_fallback_name = lead.resume_filename.replace('"', "")
    utf8_encoded_name = quote(lead.resume_filename)
    content_disposition = (
        f'attachment; filename="{ascii_fallback_name}"; '
        f"filename*=UTF-8''{utf8_encoded_name}"
    )
    return StreamingResponse(
        _iter_file(file_obj),
        media_type=lead.resume_content_type,
        headers={"Content-Disposition": content_disposition},
    )
