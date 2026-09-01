"""Email provider abstraction. `FileProvider` (the default) writes rendered
emails to disk so the whole app runs with zero external services;
`SMTPProvider` sends real SMTP — to a local Mailpit-style server with no
auth, or to a real provider (Gmail, Mailtrap, SES SMTP, ...) with
SMTP_USERNAME/SMTP_PASSWORD set. Selected by EMAIL_PROVIDER."""

import asyncio
import re
from datetime import UTC, datetime
from email.message import EmailMessage
from pathlib import Path
from typing import Protocol

import aiosmtplib

from app.core.config import get_settings

_UNSAFE_FILENAME_CHARS = re.compile(r"[^a-zA-Z0-9@._-]")


class EmailProvider(Protocol):
    async def send(
        self, *, to_email: str, subject: str, html_body: str, text_body: str
    ) -> None: ...


class FileProvider:
    def __init__(self, output_dir: Path) -> None:
        self._output_dir = output_dir

    async def send(self, *, to_email: str, subject: str, html_body: str, text_body: str) -> None:
        def _write() -> None:
            self._output_dir.mkdir(parents=True, exist_ok=True)
            timestamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
            safe_email = _UNSAFE_FILENAME_CHARS.sub("_", to_email)
            path = self._output_dir / f"{timestamp}_{safe_email}.html"
            path.write_text(html_body, encoding="utf-8")

        await asyncio.to_thread(_write)


class SMTPProvider:
    def __init__(
        self,
        *,
        host: str,
        port: int,
        from_email: str,
        username: str | None = None,
        password: str | None = None,
        use_tls: bool = False,
        start_tls: bool = False,
    ) -> None:
        self._host = host
        self._port = port
        self._from_email = from_email
        self._username = username
        self._password = password
        self._use_tls = use_tls
        self._start_tls = start_tls

    async def send(self, *, to_email: str, subject: str, html_body: str, text_body: str) -> None:
        message = EmailMessage()
        message["From"] = self._from_email
        message["To"] = to_email
        message["Subject"] = subject
        message.set_content(text_body)
        message.add_alternative(html_body, subtype="html")
        await aiosmtplib.send(
            message,
            hostname=self._host,
            port=self._port,
            username=self._username,
            password=self._password,
            use_tls=self._use_tls,
            start_tls=self._start_tls,
        )


def get_email_provider() -> EmailProvider:
    settings = get_settings()
    if settings.email_provider == "smtp":
        return SMTPProvider(
            host=settings.smtp_host,
            port=settings.smtp_port,
            from_email=settings.email_from_address,
            username=settings.smtp_username,
            password=settings.smtp_password,
            use_tls=settings.smtp_use_tls,
            start_tls=settings.smtp_start_tls,
        )
    return FileProvider(settings.email_file_path)
