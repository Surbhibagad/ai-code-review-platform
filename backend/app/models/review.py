"""CodeReview and ReviewFinding ORM models."""

from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, JSONType, TimestampMixin

if TYPE_CHECKING:
    from app.models.generated_test import GeneratedTest
    from app.models.submission import CodeSubmission


class CodeReview(Base, TimestampMixin):
    """Stores results of static, complexity, and optional AI review for a submission."""

    __tablename__ = "code_reviews"
    __table_args__ = (
        CheckConstraint("total_findings >= 0", name="non_negative_total_findings"),
        Index("ix_code_reviews_created_at_desc", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    submission_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("code_submissions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    syntax_valid: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    ai_used: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ai_model: Mapped[str | None] = mapped_column(String(120), nullable=True)

    total_findings: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    critical_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    high_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    medium_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    low_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    info_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    complexity_summary: Mapped[dict[str, Any]] = mapped_column(JSONType, nullable=False)
    tool_statuses: Mapped[list[dict[str, Any]]] = mapped_column(JSONType, nullable=False)
    ai_feedback: Mapped[dict[str, Any] | None] = mapped_column(JSONType, nullable=True)
    ai_summary: Mapped[str | None] = mapped_column(Text, nullable=True)

    submission: Mapped["CodeSubmission"] = relationship(back_populates="reviews")
    findings: Mapped[list["ReviewFinding"]] = relationship(
        back_populates="review",
        cascade="all, delete-orphan",
        order_by="ReviewFinding.line_number.asc().nullslast()",
    )
    generated_tests: Mapped[list["GeneratedTest"]] = relationship(
        back_populates="review",
    )


class ReviewFinding(Base):
    """Normalized finding emitted by a deterministic analyzer or AI reviewer."""

    __tablename__ = "review_findings"
    __table_args__ = (
        Index("ix_review_findings_review_severity", "review_id", "severity"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    review_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("code_reviews.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    source_tool: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    line_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    column_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    end_line_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    rule_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    suggestion: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_deterministic: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        nullable=False,
    )

    review: Mapped["CodeReview"] = relationship(back_populates="findings")
