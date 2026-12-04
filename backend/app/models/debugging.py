"""DebuggingSession ORM model."""

from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from sqlalchemy import Boolean, ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, JSONType, TimestampMixin

if TYPE_CHECKING:
    from app.models.submission import CodeSubmission
    from app.models.user import User


class DebuggingSession(Base, TimestampMixin):
    """Stores debugging explanations for errors and stack traces."""

    __tablename__ = "debugging_sessions"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    submission_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("code_submissions.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    language: Mapped[str] = mapped_column(String(32), default="python", nullable=False)
    error_type: Mapped[str | None] = mapped_column(String(100), index=True, nullable=True)
    error_message: Mapped[str] = mapped_column(Text, nullable=False)
    stack_trace: Mapped[str | None] = mapped_column(Text, nullable=True)
    analysis_result: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    ai_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    user: Mapped["User"] = relationship(back_populates="debugging_sessions")
    submission: Mapped["CodeSubmission | None"] = relationship(
        back_populates="debugging_sessions"
    )
