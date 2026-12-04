"""Initial schema for users, projects, submissions, reviews, findings, debug, and tests.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-04 11:22:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _json_type() -> sa.JSON:
    return sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("full_name", sa.String(length=120), nullable=True),
        sa.Column("password_hash", sa.String(length=255), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
    )
    op.create_index(op.f("ix_users_email"), "users", ["email"], unique=True)

    op.create_table(
        "projects",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"], name=op.f("fk_projects_user_id_users"), ondelete="CASCADE"
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_projects")),
        sa.UniqueConstraint("user_id", "name", name="uq_projects_user_name"),
    )
    op.create_index(op.f("ix_projects_user_id"), "projects", ["user_id"], unique=False)

    op.create_table(
        "code_submissions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("project_id", sa.Uuid(), nullable=True),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("filename", sa.String(length=128), nullable=False),
        sa.Column("source_code", sa.Text(), nullable=False),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        sa.Column("line_count", sa.Integer(), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint("line_count >= 1", name=op.f("ck_code_submissions_positive_line_count")),
        sa.CheckConstraint("byte_size >= 1", name=op.f("ck_code_submissions_positive_byte_size")),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name=op.f("fk_code_submissions_project_id_projects"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_code_submissions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_code_submissions")),
    )
    op.create_index(op.f("ix_code_submissions_code_hash"), "code_submissions", ["code_hash"], unique=False)
    op.create_index(op.f("ix_code_submissions_language"), "code_submissions", ["language"], unique=False)
    op.create_index(op.f("ix_code_submissions_project_id"), "code_submissions", ["project_id"], unique=False)
    op.create_index("ix_code_submissions_user_created", "code_submissions", ["user_id", "created_at"], unique=False)
    op.create_index(op.f("ix_code_submissions_user_id"), "code_submissions", ["user_id"], unique=False)

    op.create_table(
        "code_reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("submission_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("syntax_valid", sa.Boolean(), nullable=False),
        sa.Column("ai_used", sa.Boolean(), nullable=False),
        sa.Column("ai_model", sa.String(length=120), nullable=True),
        sa.Column("total_findings", sa.Integer(), nullable=False),
        sa.Column("critical_count", sa.Integer(), nullable=False),
        sa.Column("high_count", sa.Integer(), nullable=False),
        sa.Column("medium_count", sa.Integer(), nullable=False),
        sa.Column("low_count", sa.Integer(), nullable=False),
        sa.Column("info_count", sa.Integer(), nullable=False),
        sa.Column("complexity_summary", _json_type(), nullable=False),
        sa.Column("tool_statuses", _json_type(), nullable=False),
        sa.Column("ai_feedback", _json_type(), nullable=True),
        sa.Column("ai_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "total_findings >= 0", name=op.f("ck_code_reviews_non_negative_total_findings")
        ),
        sa.ForeignKeyConstraint(
            ["submission_id"],
            ["code_submissions.id"],
            name=op.f("fk_code_reviews_submission_id_code_submissions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_code_reviews")),
    )
    op.create_index("ix_code_reviews_created_at_desc", "code_reviews", ["created_at"], unique=False)
    op.create_index(op.f("ix_code_reviews_submission_id"), "code_reviews", ["submission_id"], unique=False)

    op.create_table(
        "review_findings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("review_id", sa.Uuid(), nullable=False),
        sa.Column("source_tool", sa.String(length=64), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=32), nullable=False),
        sa.Column("line_number", sa.Integer(), nullable=True),
        sa.Column("column_number", sa.Integer(), nullable=True),
        sa.Column("end_line_number", sa.Integer(), nullable=True),
        sa.Column("rule_id", sa.String(length=128), nullable=True),
        sa.Column("message", sa.Text(), nullable=False),
        sa.Column("suggestion", sa.Text(), nullable=True),
        sa.Column("is_deterministic", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["review_id"],
            ["code_reviews.id"],
            name=op.f("fk_review_findings_review_id_code_reviews"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_review_findings")),
    )
    op.create_index(op.f("ix_review_findings_review_id"), "review_findings", ["review_id"], unique=False)
    op.create_index("ix_review_findings_review_severity", "review_findings", ["review_id", "severity"], unique=False)
    op.create_index(op.f("ix_review_findings_severity"), "review_findings", ["severity"], unique=False)

    op.create_table(
        "debugging_sessions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("submission_id", sa.Uuid(), nullable=True),
        sa.Column("language", sa.String(length=32), nullable=False),
        sa.Column("error_type", sa.String(length=100), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=False),
        sa.Column("stack_trace", sa.Text(), nullable=True),
        sa.Column("analysis_result", _json_type(), nullable=False),
        sa.Column("ai_used", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["submission_id"],
            ["code_submissions.id"],
            name=op.f("fk_debugging_sessions_submission_id_code_submissions"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_debugging_sessions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_debugging_sessions")),
    )
    op.create_index(op.f("ix_debugging_sessions_error_type"), "debugging_sessions", ["error_type"], unique=False)
    op.create_index(op.f("ix_debugging_sessions_submission_id"), "debugging_sessions", ["submission_id"], unique=False)
    op.create_index(op.f("ix_debugging_sessions_user_id"), "debugging_sessions", ["user_id"], unique=False)

    op.create_table(
        "generated_tests",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("submission_id", sa.Uuid(), nullable=False),
        sa.Column("review_id", sa.Uuid(), nullable=True),
        sa.Column("test_code", sa.Text(), nullable=False),
        sa.Column("validation_status", sa.String(length=32), nullable=False),
        sa.Column("execution_report", _json_type(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["review_id"],
            ["code_reviews.id"],
            name=op.f("fk_generated_tests_review_id_code_reviews"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["submission_id"],
            ["code_submissions.id"],
            name=op.f("fk_generated_tests_submission_id_code_submissions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_generated_tests")),
    )
    op.create_index(op.f("ix_generated_tests_review_id"), "generated_tests", ["review_id"], unique=False)
    op.create_index(op.f("ix_generated_tests_submission_id"), "generated_tests", ["submission_id"], unique=False)
    op.create_index(op.f("ix_generated_tests_validation_status"), "generated_tests", ["validation_status"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_generated_tests_validation_status"), table_name="generated_tests")
    op.drop_index(op.f("ix_generated_tests_submission_id"), table_name="generated_tests")
    op.drop_index(op.f("ix_generated_tests_review_id"), table_name="generated_tests")
    op.drop_table("generated_tests")

    op.drop_index(op.f("ix_debugging_sessions_user_id"), table_name="debugging_sessions")
    op.drop_index(op.f("ix_debugging_sessions_submission_id"), table_name="debugging_sessions")
    op.drop_index(op.f("ix_debugging_sessions_error_type"), table_name="debugging_sessions")
    op.drop_table("debugging_sessions")

    op.drop_index(op.f("ix_review_findings_severity"), table_name="review_findings")
    op.drop_index("ix_review_findings_review_severity", table_name="review_findings")
    op.drop_index(op.f("ix_review_findings_review_id"), table_name="review_findings")
    op.drop_table("review_findings")

    op.drop_index(op.f("ix_code_reviews_submission_id"), table_name="code_reviews")
    op.drop_index("ix_code_reviews_created_at_desc", table_name="code_reviews")
    op.drop_table("code_reviews")

    op.drop_index(op.f("ix_code_submissions_user_id"), table_name="code_submissions")
    op.drop_index("ix_code_submissions_user_created", table_name="code_submissions")
    op.drop_index(op.f("ix_code_submissions_project_id"), table_name="code_submissions")
    op.drop_index(op.f("ix_code_submissions_language"), table_name="code_submissions")
    op.drop_index(op.f("ix_code_submissions_code_hash"), table_name="code_submissions")
    op.drop_table("code_submissions")

    op.drop_index(op.f("ix_projects_user_id"), table_name="projects")
    op.drop_table("projects")

    op.drop_index(op.f("ix_users_email"), table_name="users")
    op.drop_table("users")
