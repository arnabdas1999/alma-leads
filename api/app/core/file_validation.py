"""Extension allowlist and magic-byte sniffing for uploaded resumes. Two
independent checks — filename extension and sniffed content — must both
agree, which is what catches a renamed executable."""

from pathlib import Path

import magic

ALLOWED_EXTENSIONS: dict[str, set[str]] = {
    ".pdf": {"application/pdf"},
    ".doc": {"application/msword"},
    ".docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        # .docx is a zip container; some libmagic databases report the
        # outer container type rather than unzipping to inspect it.
        "application/zip",
    },
}

_GENERIC_FALLBACK_CONTENT_TYPES = {"application/octet-stream", "binary/octet-stream"}


def extension_for(filename: str) -> str:
    return Path(filename).suffix.lower()


def is_allowed_extension(extension: str) -> bool:
    return extension in ALLOWED_EXTENSIONS


def sniff_mime_type(file_path: Path) -> str:
    return magic.from_file(str(file_path), mime=True)


def sniffed_type_matches_extension(extension: str, sniffed_mime: str) -> bool:
    return sniffed_mime in ALLOWED_EXTENSIONS.get(extension, set())


def declared_type_is_plausible(*, declared_content_type: str, sniffed_mime: str) -> bool:
    """The client-declared Content-Type must either match what we actually
    sniffed, or be a generic fallback a browser/OS uses when it has no
    better guess — anything else (e.g. declaring application/pdf for a file
    that sniffs as a Windows executable) is a mismatch."""
    if declared_content_type == sniffed_mime:
        return True
    return declared_content_type in _GENERIC_FALLBACK_CONTENT_TYPES
