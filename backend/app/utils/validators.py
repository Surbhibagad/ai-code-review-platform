"""Pure utility functions for untrusted code and filename validation."""

import hashlib
import re
from pathlib import PurePosixPath

from app.core.exceptions import InvalidFileUploadError, PayloadTooLargeError

_SAFE_FILENAME_RE = re.compile(r"^[A-Za-z0-9._-]+$")
MAX_FILENAME_LENGTH = 128


def sanitize_filename(raw_filename: str | None) -> str | None:
    """Extract a safe single-segment filename and block path traversal attempts.

    Returns ``None`` when ``raw_filename`` is ``None`` or blank.
    Raises ``InvalidFileUploadError`` for null bytes, traversal names,
    or unsafe characters.
    """
    if raw_filename is None:
        return None

    stripped = raw_filename.strip()
    if not stripped:
        return None

    if "\x00" in stripped:
        raise InvalidFileUploadError("Filename contains an invalid null byte.")

    # Normalize both Windows and POSIX separators before extracting basename.
    basename = PurePosixPath(stripped.replace("\\", "/")).name
    if basename in {"", ".", ".."}:
        raise InvalidFileUploadError("Filename is invalid or attempts path traversal.")

    if len(basename) > MAX_FILENAME_LENGTH:
        raise InvalidFileUploadError(
            f"Filename exceeds maximum length of {MAX_FILENAME_LENGTH} characters."
        )

    if not _SAFE_FILENAME_RE.match(basename):
        raise InvalidFileUploadError(
            "Filename may contain only letters, numbers, dots, underscores, and hyphens."
        )

    return basename


def decode_utf8_within_limit(raw_bytes: bytes, max_bytes: int) -> str:
    """Validate byte size before decoding untrusted bytes as UTF-8 text."""
    if len(raw_bytes) > max_bytes:
        raise PayloadTooLargeError(
            f"Payload size ({len(raw_bytes)} bytes) exceeds limit of {max_bytes} bytes.",
            max_bytes=max_bytes,
        )

    try:
        return raw_bytes.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise InvalidFileUploadError("Uploaded file must be valid UTF-8 text.") from exc


def compute_sha256(text: str) -> str:
    """Return lowercase hexadecimal SHA-256 digest of UTF-8 encoded text."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def count_lines(text: str) -> int:
    """Count total lines in normalized source code."""
    if not text:
        return 0
    return len(text.splitlines())
