"""Fakes used across the test suite: an in-memory StorageBackend so tests
never touch var/uploads, and an EmailProvider that records sends instead of
writing files or talking to SMTP."""

import io
from pathlib import Path
from typing import BinaryIO


class InMemoryStorageBackend:
    def __init__(self) -> None:
        self.objects: dict[str, bytes] = {}

    async def save(self, key: str, source_path: Path) -> None:
        self.objects[key] = source_path.read_bytes()
        source_path.unlink(missing_ok=True)

    async def open_read(self, key: str) -> BinaryIO:
        return io.BytesIO(self.objects[key])


class SentEmail:
    def __init__(self, to_email: str, subject: str, html_body: str, text_body: str) -> None:
        self.to_email = to_email
        self.subject = subject
        self.html_body = html_body
        self.text_body = text_body


class FakeEmailProvider:
    def __init__(self) -> None:
        self.sent: list[SentEmail] = []

    async def send(self, *, to_email: str, subject: str, html_body: str, text_body: str) -> None:
        self.sent.append(SentEmail(to_email, subject, html_body, text_body))


class AlwaysFailingEmailProvider:
    """Every send raises, for exercising the outbox's dead-letter path."""

    async def send(self, *, to_email: str, subject: str, html_body: str, text_body: str) -> None:
        raise RuntimeError("simulated send failure")
