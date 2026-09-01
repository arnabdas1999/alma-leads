import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.enums import LeadState


class LeadListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    first_name: str
    last_name: str
    email: str
    state: LeadState
    created_at: datetime


class LeadListResponse(BaseModel):
    items: list[LeadListItem]
    total: int
    limit: int
    offset: int


class LeadCreateResponse(BaseModel):
    """Deliberately minimal: no PII is echoed back to an unauthenticated
    caller, only the identifier and state."""

    id: uuid.UUID
    state: LeadState


class LeadTransitionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    from_state: LeadState | None
    to_state: LeadState
    actor_id: uuid.UUID | None
    note: str | None
    created_at: datetime


class LeadDetail(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    first_name: str
    last_name: str
    email: str
    state: LeadState
    resume_filename: str
    resume_content_type: str
    resume_size_bytes: int
    first_contacted_at: datetime | None
    created_at: datetime
    updated_at: datetime
    transitions: list[LeadTransitionOut]


class LeadStateUpdateRequest(BaseModel):
    to_state: LeadState
    note: str | None = None
