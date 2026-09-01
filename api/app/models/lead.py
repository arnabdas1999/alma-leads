import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, Enum, Index, String, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.enums import LeadState
from app.models.mixins import TimestampMixin


class Lead(TimestampMixin, Base):
    __tablename__ = "leads"
    __table_args__ = (
        # Dominant query is "latest leads first, optionally filtered by state".
        Index("ix_leads_state_created_at", "state", text("created_at DESC")),
        Index("ix_leads_email", "email"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)

    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    email: Mapped[str] = mapped_column(String(320), nullable=False)

    state: Mapped[LeadState] = mapped_column(
        Enum(
            LeadState,
            name="lead_state",
            native_enum=False,
            create_constraint=True,
            validate_strings=True,
        ),
        nullable=False,
        default=LeadState.PENDING,
        server_default=LeadState.PENDING.value,
    )

    resume_key: Mapped[str] = mapped_column(String(512), nullable=False)
    resume_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    resume_content_type: Mapped[str] = mapped_column(String(255), nullable=False)
    resume_size_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    resume_sha256: Mapped[str] = mapped_column(String(64), nullable=False)

    first_contacted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
