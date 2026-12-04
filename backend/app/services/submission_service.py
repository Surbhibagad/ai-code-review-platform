"""Business logic for validating, normalizing, and persisting submitted source code."""

from datetime import UTC, datetime
from pathlib import PurePosixPath
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.exceptions import (
    InvalidFileUploadError,
    PayloadTooLargeError,
    UnsupportedLanguageError,
)
from app.models.project import Project
from app.models.submission import CodeSubmission
from app.models.user import User
from app.schemas.common import (
    ACTIVE_LANGUAGES,
    LANGUAGE_EXTENSIONS,
    SupportedLanguage,
)
from app.schemas.submission import CodeSubmissionResponse, CodeSubmitRequest
from app.utils.validators import (
    compute_sha256,
    count_lines,
    decode_utf8_within_limit,
    sanitize_filename,
)


class SubmissionService:
    """Handles code submission validation, sanitization, and optional persistence."""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def submit_code(
        self,
        payload: CodeSubmitRequest,
        *,
        db: Session | None = None,
        user: User | None = None,
    ) -> CodeSubmissionResponse:
        """Validate a JSON code submission and persist it when a DB session is provided."""
        self._ensure_active_language(payload.language)

        encoded = payload.source_code.encode("utf-8")
        if len(encoded) > self._settings.max_code_size_bytes:
            raise PayloadTooLargeError(
                (
                    f"Source code size ({len(encoded)} bytes) exceeds maximum allowed "
                    f"{self._settings.max_code_size_bytes} bytes."
                ),
                max_bytes=self._settings.max_code_size_bytes,
            )

        safe_filename = sanitize_filename(payload.filename)
        if safe_filename is not None:
            self._ensure_matching_extension(safe_filename, payload.language)
        else:
            safe_filename = self._default_filename(payload.language)

        return self._persist_or_build(
            source_code=payload.source_code,
            byte_size=len(encoded),
            language=payload.language,
            filename=safe_filename,
            project_name=payload.project_name,
            db=db,
            user=user,
        )

    def submit_uploaded_file(
        self,
        *,
        raw_bytes: bytes,
        original_filename: str | None,
        language: SupportedLanguage,
        project_name: str | None = None,
        db: Session | None = None,
        user: User | None = None,
    ) -> CodeSubmissionResponse:
        """Validate an uploaded source file safely without touching host filesystem."""
        self._ensure_active_language(language)

        safe_filename = sanitize_filename(original_filename)
        if safe_filename is None:
            raise InvalidFileUploadError("Uploaded file must include a valid filename.")

        self._ensure_matching_extension(safe_filename, language)

        if not raw_bytes:
            raise InvalidFileUploadError("Uploaded file is empty.")

        source_code = decode_utf8_within_limit(
            raw_bytes, max_bytes=self._settings.max_upload_size_bytes
        )
        if not source_code.strip():
            raise InvalidFileUploadError(
                "Uploaded file must not contain only whitespace."
            )

        cleaned_project = project_name.strip() if project_name else None
        return self._persist_or_build(
            source_code=source_code,
            byte_size=len(raw_bytes),
            language=language,
            filename=safe_filename,
            project_name=cleaned_project or None,
            db=db,
            user=user,
        )

    def _persist_or_build(
        self,
        *,
        source_code: str,
        byte_size: int,
        language: SupportedLanguage,
        filename: str,
        project_name: str | None,
        db: Session | None,
        user: User | None,
    ) -> CodeSubmissionResponse:
        line_count = count_lines(source_code)
        code_hash = compute_sha256(source_code)

        if db is not None and user is not None:
            try:
                project_id: UUID | None = None
                if project_name:
                    project = db.scalar(
                        select(Project).where(
                            Project.user_id == user.id,
                            Project.name == project_name,
                        )
                    )
                    if project is None:
                        project = Project(user_id=user.id, name=project_name)
                        db.add(project)
                        db.flush()
                    project_id = project.id

                submission = CodeSubmission(
                    user_id=user.id,
                    project_id=project_id,
                    language=language.value,
                    filename=filename,
                    source_code=source_code,
                    code_hash=code_hash,
                    line_count=line_count,
                    byte_size=byte_size,
                )
                db.add(submission)
                db.commit()
                db.refresh(submission)
            except Exception:
                db.rollback()
                raise

            return CodeSubmissionResponse(
                submission_id=submission.id,
                language=language,
                filename=filename,
                project_name=project_name,
                line_count=line_count,
                byte_size=byte_size,
                code_hash=code_hash,
                status="validated",
                persisted=True,
                accepted_at=submission.created_at,
                message="Submission validated and saved to database.",
            )

        return CodeSubmissionResponse(
            submission_id=uuid4(),
            language=language,
            filename=filename,
            project_name=project_name,
            line_count=line_count,
            byte_size=byte_size,
            code_hash=code_hash,
            status="validated",
            persisted=False,
            accepted_at=datetime.now(UTC),
            message="Submission validated (ephemeral mode).",
        )

    @staticmethod
    def _ensure_active_language(language: SupportedLanguage) -> None:
        if language not in ACTIVE_LANGUAGES:
            raise UnsupportedLanguageError(language.value)

    @staticmethod
    def _ensure_matching_extension(
        filename: str, language: SupportedLanguage
    ) -> None:
        extension = PurePosixPath(filename).suffix.lower()
        allowed = LANGUAGE_EXTENSIONS[language]
        if extension not in allowed:
            raise InvalidFileUploadError(
                f"File extension '{extension or '(none)'}' is not valid for {language.value}. "
                f"Allowed: {', '.join(allowed)}"
            )

    @staticmethod
    def _default_filename(language: SupportedLanguage) -> str:
        default_ext = LANGUAGE_EXTENSIONS[language][0]
        return f"snippet{default_ext}"
