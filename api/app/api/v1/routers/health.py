from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/healthz")
async def healthz() -> dict[str, str]:
    """Liveness check. Deliberately does not touch the database or any
    other dependency — a DB blip should not flip this to unhealthy."""
    return {"status": "ok"}
