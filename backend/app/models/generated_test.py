"""GeneratedTest ORM model."""

from typing import TYPE_CHECKING, Any
from uuid import UUID, uuid4

from sqlalchemy import ForeignKey, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, JSONType, TimestampMixin

if TYPE_CHECKING:
    from app.models.review import CodeReview
    from app.models.submission import CodeSubmission


class GeneratedTest(Base, TimestampMixin):
    """Stores generated Pytest code and validation/sandbox execution reports."""

    __tablename__ = "generated_tests"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    submission_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("code_submissions.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    review_id: Mapped[UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("code_reviews.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    test_code: Mapped[str] = mapped_column(Text, nullable=False)
    validation_status: Mapped[str] = mapped_column(
        String(32), default="pending", index=True, nullable=False
    )
    execution_report: Mapped[dict[str, Any] | None] = mapped_column(
        JSONType, nullable=True
    )

    submission: Mapped["CodeSubmission"] = relationship(back_populates="generated_tests")
    review: Mapped["CodeReview | None"] = relationship(back_populates="generated_tests")
