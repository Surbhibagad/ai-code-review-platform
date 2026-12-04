"""Unit tests for filename sanitization, decoding, and hashing utilities."""

import pytest

from app.core.exceptions import InvalidFileUploadError, PayloadTooLargeError
from app.utils.validators import (
    compute_sha256,
    count_lines,
    decode_utf8_within_limit,
    sanitize_filename,
)


def test_sanitize_filename_strips_posix_and_windows_paths() -> None:
    assert sanitize_filename("../../etc/passwd.py") == "passwd.py"
    assert sanitize_filename(r"C:\Users\dev\sample_1.py") == "sample_1.py"
    assert sanitize_filename("   ") is None
    assert sanitize_filename(None) is None


@pytest.mark.parametrize(
    "bad_name",
    [
        "evil\x00.py",
        "..",
        ".",
        "bad file name.py",
        "semi;colon.py",
        "a" * 129 + ".py",
    ],
)
def test_sanitize_filename_rejects_unsafe_names(bad_name: str) -> None:
    with pytest.raises(InvalidFileUploadError):
        sanitize_filename(bad_name)


def test_decode_utf8_within_limit_handles_size_and_encoding() -> None:
    assert decode_utf8_within_limit(b"print('ok')", max_bytes=32) == "print('ok')"

    with pytest.raises(PayloadTooLargeError):
        decode_utf8_within_limit(b"x" * 33, max_bytes=32)

    with pytest.raises(InvalidFileUploadError):
        decode_utf8_within_limit(b"\xff\xfe\x00", max_bytes=32)


def test_compute_sha256_and_count_lines() -> None:
    digest = compute_sha256("a = 1\nb = 2\n")
    assert len(digest) == 64
    assert digest == compute_sha256("a = 1\nb = 2\n")
    assert count_lines("a = 1\nb = 2\n") == 2
    assert count_lines("") == 0
