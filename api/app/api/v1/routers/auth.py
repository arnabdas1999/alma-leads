from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.deps import get_current_user
from app.core.config import get_settings
from app.core.errors import RateLimited
from app.core.rate_limit import login_email_limiter, login_ip_limiter
from app.core.security import ACCESS_TOKEN_COOKIE_NAME, ACCESS_TOKEN_TTL, create_access_token
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import LoginRequest
from app.schemas.user import UserOut
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _client_ip(request: Request) -> str:
    return request.client.host if request.client else "unknown"


@router.post("/login", response_model=UserOut)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    session: AsyncSession = Depends(get_db),
) -> User:
    settings = get_settings()
    ip = _client_ip(request)

    if not login_ip_limiter.check(ip, limit=settings.rate_limit_per_hour, window_seconds=3600):
        raise RateLimited("Too many login attempts. Try again later.")
    if not login_email_limiter.check(
        payload.email.lower(), limit=settings.rate_limit_per_hour, window_seconds=3600
    ):
        raise RateLimited("Too many login attempts. Try again later.")

    user = await AuthService(session).authenticate(email=payload.email, password=payload.password)

    token = create_access_token(user_id=user.id, role=user.role.value)
    response.set_cookie(
        key=ACCESS_TOKEN_COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=int(ACCESS_TOKEN_TTL.total_seconds()),
        path="/",
    )
    return user


@router.post("/logout", status_code=204)
async def logout(response: Response, _: User = Depends(get_current_user)) -> None:
    response.delete_cookie(key=ACCESS_TOKEN_COOKIE_NAME, path="/")


@router.get("/me", response_model=UserOut)
async def me(current_user: User = Depends(get_current_user)) -> User:
    return current_user
