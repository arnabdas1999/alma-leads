import unicodedata
import uuid
from dataclasses import dataclass
from pathlib import Path

from email_validator import EmailNotValidError, validate_email
from fastapi import UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.errors import BadRequest, PayloadTooLarge, RateLimited
from app.core.file_validation import (
    declared_type_is_plausible,
    extension_for,
    is_allowed_extension,
    sniff_mime_type,
    sniffed_type_matches_extension,
)
from app.core.rate_limit import lead_submission_limiter
from app.core.storage import StorageBackend, get_storage_backend
from app.models.enums import LeadState
from app.repositories.lead_repository import LeadRepository
from app.repositories.lead_state_transition_repository import LeadStateTransitionRepository
from app.repositories.outbox_repository import OutboxRepository
from app.services.upload_stream import UploadTooLargeError, stream_upload_to_temp_file

MAX_NAME_LENGTH = 100


@dataclass
class LeadSubmissionResult:
    id: uuid.UUID
    state: LeadState


class LeadSubmissionService:
    def __init__(self, session: AsyncSession, *, storage: StorageBackend | None = None) -> None:
        self._session = session
        self._settings = get_settings()
        self._storage = storage or get_storage_backend()

    async def submit(
        self,
        *,
        client_ip: str,
        first_name: str,
        last_name: str,
        email: str,
        honeypot: str,
        resume: UploadFile,
    ) -> LeadSubmissionResult:
        if not lead_submission_limiter.check(
            client_ip, limit=self._settings.rate_limit_per_hour, window_seconds=3600
        ):
            raise RateLimited("Too many submissions. Try again later.")

        # A bot filled in a field real users never see. Behave exactly like a
        # real success so it learns nothing, but never touch the database or
        # send an email — and never even look at the uploaded file.
        if honeypot:
            return LeadSubmissionResult(id=uuid.uuid4(), state=LeadState.PENDING)

        first_name = self._validate_name(first_name, field="first_name")
        last_name = self._validate_name(last_name, field="last_name")
        email = self._validate_email(email)

        original_filename = resume.filename or ""
        extension = extension_for(original_filename)

        try:
            tmp_path, size_bytes, sha256_hex = await stream_upload_to_temp_file(
                resume,
                max_bytes=self._settings.max_upload_bytes,
                tmp_dir=self._settings.storage_local_path / ".tmp",
            )
        except UploadTooLargeError as exc:
            actual_mb = exc.bytes_read / (1024 * 1024)
            limit_mb = self._settings.max_upload_bytes / (1024 * 1024)
            raise PayloadTooLarge(
                f"That file is {actual_mb:.1f} MB. The limit is {limit_mb:.0f} MB."
            ) from exc

        try:
            if not is_allowed_extension(extension):
                raise BadRequest(
                    f"'{extension or 'that file type'}' isn't accepted. "
                    "Upload a .pdf, .doc, or .docx."
                )

            sniffed_mime = sniff_mime_type(tmp_path)
            if not sniffed_type_matches_extension(extension, sniffed_mime):
                raise BadRequest("That file's contents don't match its extension.")

            declared_content_type = resume.content_type or ""
            if not declared_type_is_plausible(
                declared_content_type=declared_content_type, sniffed_mime=sniffed_mime
            ):
                raise BadRequest("That file's contents don't match its declared type.")

            lead_id = uuid.uuid4()
            storage_key = f"leads/{lead_id}/{uuid.uuid4()}{extension}"
            await self._storage.save(storage_key, tmp_path)
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise

        display_filename = self._sanitize_display_filename(original_filename)

        lead = await LeadRepository(self._session).create(
            id=lead_id,
            first_name=first_name,
            last_name=last_name,
            email=email,
            resume_key=storage_key,
            resume_filename=display_filename,
            resume_content_type=sniffed_mime,
            resume_size_bytes=size_bytes,
            resume_sha256=sha256_hex,
        )
        await LeadStateTransitionRepository(self._session).create(
            lead_id=lead.id, from_state=None, to_state=LeadState.PENDING
        )

        outbox = OutboxRepository(self._session)
        await outbox.enqueue(
            template="lead.prospect_confirmation",
            to_email=lead.email,
            payload={"lead_id": str(lead.id), "first_name": lead.first_name},
            idempotency_key=f"lead:{lead.id}:prospect_confirmation",
        )
        await outbox.enqueue(
            template="lead.attorney_notification",
            to_email=self._settings.attorney_notification_email,
            payload={
                "lead_id": str(lead.id),
                "first_name": lead.first_name,
                "last_name": lead.last_name,
                "email": lead.email,
                "lead_url": f"{self._settings.frontend_base_url}/leads/{lead.id}",
            },
            idempotency_key=f"lead:{lead.id}:attorney_notification",
        )

        await self._session.commit()
        return LeadSubmissionResult(id=lead.id, state=lead.state)

    @staticmethod
    def _validate_name(value: str, *, field: str) -> str:
        normalized = unicodedata.normalize("NFKC", value).strip()
        if not (1 <= len(normalized) <= MAX_NAME_LENGTH):
            label = field.replace("_", " ").title()
            raise BadRequest(
                f"{label} must be between 1 and {MAX_NAME_LENGTH} characters."
            )
        return normalized

    @staticmethod
    def _validate_email(value: str) -> str:
        try:
            result = validate_email(value, check_deliverability=False)
        except EmailNotValidError as exc:
            raise BadRequest("That doesn't look like a valid email address.") from exc
        return result.normalized

    @staticmethod
    def _sanitize_display_filename(filename: str) -> str:
        # Never used as a path component — stored purely for display — but
        # still stripped of any path separators and truncated defensively.
        name = Path(filename).name
        name = unicodedata.normalize("NFKC", name).strip()
        return name[:255] if name else "resume"
