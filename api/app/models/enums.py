import enum


class UserRole(enum.StrEnum):
    ATTORNEY = "ATTORNEY"
    ADMIN = "ADMIN"


class LeadState(enum.StrEnum):
    PENDING = "PENDING"
    REACHED_OUT = "REACHED_OUT"


class OutboxStatus(enum.StrEnum):
    PENDING = "PENDING"
    SENT = "SENT"
    FAILED = "FAILED"
    DEAD = "DEAD"
