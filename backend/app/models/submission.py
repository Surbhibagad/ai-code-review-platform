"""CodeSubmission ORM model."""

from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, ForeignKey, Index, Integer, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.debugging import DebuggingSession
    from app.models.generated_test import GeneratedTest
    from app.models.project import Project
    from app.models.review import CodeReview
    from app.models.user import User


class CodeSubmission(Base, TimestampMixin):
    """Stores validated source code submitted by a user."""

    __tablename__ = "code_submissions"
    __table_args__ = (
        CheckConstraint("line_count >= 1", name="positive_line_count"),
        CheckConstraint("byte_size >= 1", name="positive_byte_size"),
        Index("ix_code_submissions_user_created", "user_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    project_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("projects.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    language: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    filename: Mapped[str] = mapped_column(String(128), nullable=False)
    source_code: Mapped[str] = mapped_column(Text, nullable=False)
    code_hash: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    line_count: Mapped[int] = mapped_column(Integer, nullable=False)
    byte_size: Mapped[int] = mapped_column(Integer, nullable=False)

    user: Mapped["User"] = relationship(back_populates="submissions")
    project: Mapped["Project | None"] = relationship(back_populates="submissions")
    reviews: Mapped[list["CodeReview"]] = relationship(
        back_populates="submission",
        cascade="all, delete-orphan",
    )
    debugging_sessions: Mapped[list["DebuggingSession"]] = relationship(
        back_populates="submission",
        cascade="all, delete-orphan",
    )
    generated_tests: Mapped[list["GeneratedTest"]] = relationship(
        back_populates="submission",
        cascade="all, delete-orphan",
    )
