"""User ORM model."""

from typing import TYPE_CHECKING
from uuid import UUID, uuid4

from sqlalchemy import Boolean, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin

if TYPE_CHECKING:
    from app.models.debugging import DebuggingSession
    from app.models.project import Project
    from app.models.submission import CodeSubmission


class User(Base, TimestampMixin):
    """Registered platform user or local workspace owner."""

    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    full_name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    projects: Mapped[list["Project"]] = relationship(
        back_populates="owner",
        cascade="all, delete-orphan",
    )
    submissions: Mapped[list["CodeSubmission"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    debugging_sessions: Mapped[list["DebuggingSession"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
