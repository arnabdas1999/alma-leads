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
