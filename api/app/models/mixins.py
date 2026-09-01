from datetime import datetime
from typing import Any

from sqlalchemy import DateTime, func
from sqlalchemy.orm import Mapped, declared_attr, mapped_column


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    @declared_attr.directive
    def __mapper_args__(cls) -> dict[str, Any]:
        # updated_at is computed server-side (onupdate=func.now()), so
        # without eager_defaults the ORM marks it expired after an UPDATE;
        # accessing it later outside an awaited refresh crashes async
        # SQLAlchemy with MissingGreenlet. Fetch it via RETURNING instead.
        return {"eager_defaults": True}
