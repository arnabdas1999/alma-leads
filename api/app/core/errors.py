"""Domain error hierarchy and RFC 9457 (application/problem+json) handlers.

Routers raise a DomainError subclass; services/repositories raise them too.
Handlers below translate any exception into a problem+json body and never
leak a traceback to the client.
"""

from __future__ import annotations

from typing import Any

import structlog
from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = structlog.get_logger(__name__)

PROBLEM_JSON = "application/problem+json"


class DomainError(Exception):
    status_code: int = status.HTTP_400_BAD_REQUEST
    title: str = "Bad Request"
    type_: str = "about:blank"

    def __init__(self, detail: str, **extra: Any) -> None:
        super().__init__(detail)
        self.detail = detail
        self.extra = extra


class BadRequest(DomainError):
    status_code = status.HTTP_400_BAD_REQUEST
    title = "Bad Request"


class NotFound(DomainError):
    status_code = status.HTTP_404_NOT_FOUND
    title = "Not Found"


class Conflict(DomainError):
    status_code = status.HTTP_409_CONFLICT
    title = "Conflict"


class Unauthorized(DomainError):
    status_code = status.HTTP_401_UNAUTHORIZED
    title = "Unauthorized"


class Forbidden(DomainError):
    status_code = status.HTTP_403_FORBIDDEN
    title = "Forbidden"


class RateLimited(DomainError):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    title = "Too Many Requests"


class UnprocessableEntity(DomainError):
    status_code = status.HTTP_422_UNPROCESSABLE_CONTENT
    title = "Unprocessable Entity"


class PayloadTooLarge(DomainError):
    status_code = status.HTTP_413_CONTENT_TOO_LARGE
    title = "Payload Too Large"


def _correlation_id(request: Request) -> str | None:
    return getattr(request.state, "correlation_id", None)


def _problem_response(
    request: Request, status_code: int, title: str, detail: str, **extra: Any
) -> JSONResponse:
    body = {
        "type": "about:blank",
        "title": title,
        "status": status_code,
        "detail": detail,
        "correlation_id": _correlation_id(request),
        **extra,
    }
    return JSONResponse(status_code=status_code, content=body, media_type=PROBLEM_JSON)


def register_exception_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def domain_error_handler(request: Request, exc: DomainError) -> JSONResponse:
        return _problem_response(request, exc.status_code, exc.title, exc.detail, **exc.extra)

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        return _problem_response(
            request,
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Unprocessable Entity",
            "The request failed validation.",
            errors=exc.errors(),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(
        request: Request, exc: StarletteHTTPException
    ) -> JSONResponse:
        return _problem_response(request, exc.status_code, exc.detail or "Error", str(exc.detail))

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_exception", correlation_id=_correlation_id(request))
        return _problem_response(
            request,
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "Internal Server Error",
            "An unexpected error occurred.",
        )
