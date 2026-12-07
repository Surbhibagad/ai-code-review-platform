"""Service orchestrating code review persistence, history pagination, and dashboard metrics."""

import math
from collections import defaultdict
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.ai.ollama_provider import OllamaAIProvider
from app.core.config import Settings
from app.core.exceptions import ForbiddenError, ResourceNotFoundError
from app.models.project import Project
from app.models.review import CodeReview, ReviewFinding
from app.models.submission import CodeSubmission
from app.models.user import User
from app.schemas.ai import AIReviewFeedback
from app.schemas.analysis import (
    AnalysisFinding,
    CodeAnalyzeRequest,
    ComplexitySummary,
    FindingCategory,
    SeverityLevel,
    ToolExecutionStatus,
)
from app.schemas.review import (
    CodeReviewRequest,
    DailyReviewTrend,
    DashboardMetricsResponse,
    DeleteReviewResponse,
    GeneratedTestPreview,
    ReviewDetailResponse,
    ReviewHistoryResponse,
    ReviewSummaryItem,
)
from app.services.ai_review_service import AIReviewService
from app.services.analysis_service import AnalysisService
from app.utils.validators import compute_sha256, count_lines


class ReviewService:
    """Coordinates static analysis, optional AI review, persistence, history, and metrics."""

    def __init__(
        self,
        settings: Settings,
        analysis_service: AnalysisService | None = None,
        ai_review_service: AIReviewService | None = None,
    ) -> None:
        self._settings = settings
        self._analysis_service = analysis_service or AnalysisService(settings=settings)
        self._ai_review_service = ai_review_service or AIReviewService(
            settings=settings,
            provider=OllamaAIProvider(settings=settings),
        )

    def create_and_persist_review(
        self,
        db: Session,
        user: User,
        payload: CodeReviewRequest,
    ) -> ReviewDetailResponse:
        """Analyze submitted code and persist submission, review, and findings atomically."""
        analysis = self._analysis_service.analyze_code(
            CodeAnalyzeRequest(
                source_code=payload.source_code,
                language=payload.language,
                filename=payload.filename,
                include_ruff=payload.include_ruff,
                include_semgrep=payload.include_semgrep,
            )
        )

        ai_used = False
        ai_model: str | None = None
        ai_summary: str | None = None
        ai_feedback_dict: dict | None = None
        ai_notice: str | None = None

        if payload.use_ai:
            ai_outcome = self._ai_review_service.review_with_fallback(
                source_code=payload.source_code,
                language=payload.language.value,
                filename=analysis.filename,
                syntax_valid=analysis.syntax_valid,
                static_findings=analysis.findings,
                complexity=analysis.complexity,
            )
            ai_used = ai_outcome.ai_used
            ai_model = ai_outcome.ai_model
            ai_notice = ai_outcome.notice
            if ai_outcome.feedback is not None:
                ai_summary = ai_outcome.feedback.summary
                ai_feedback_dict = ai_outcome.feedback.model_dump(mode="json")
        else:
            ai_notice = "AI review skipped by request (use_ai=false). Deterministic static analysis completed."

        encoded_size = len(payload.source_code.encode("utf-8"))

        try:
            project = self._resolve_or_create_project(db, user.id, payload.project_name)

            submission = CodeSubmission(
                user_id=user.id,
                project_id=project.id if project else None,
                language=payload.language.value,
                filename=analysis.filename,
                source_code=payload.source_code,
                code_hash=compute_sha256(payload.source_code),
                line_count=count_lines(payload.source_code),
                byte_size=encoded_size,
            )
            db.add(submission)
            db.flush()

            review = CodeReview(
                submission_id=submission.id,
                status="completed" if analysis.syntax_valid else "syntax_error",
                syntax_valid=analysis.syntax_valid,
                ai_used=ai_used,
                ai_model=ai_model,
                total_findings=analysis.total_findings,
                critical_count=analysis.severity_counts.get(SeverityLevel.CRITICAL.value, 0),
                high_count=analysis.severity_counts.get(SeverityLevel.HIGH.value, 0),
                medium_count=analysis.severity_counts.get(SeverityLevel.MEDIUM.value, 0),
                low_count=analysis.severity_counts.get(SeverityLevel.LOW.value, 0),
                info_count=analysis.severity_counts.get(SeverityLevel.INFO.value, 0),
                complexity_summary=analysis.complexity.model_dump(mode="json"),
                tool_statuses=[t.model_dump(mode="json") for t in analysis.tools],
                ai_feedback=ai_feedback_dict,
                ai_summary=ai_summary,
            )
            db.add(review)
            db.flush()

            for finding in analysis.findings:
                db.add(
                    ReviewFinding(
                        review_id=review.id,
                        source_tool=finding.source_tool,
                        category=finding.category.value,
                        severity=finding.severity.value,
                        line_number=finding.line_number,
                        column_number=finding.column_number,
                        end_line_number=finding.end_line_number,
                        rule_id=finding.rule_id,
                        message=finding.message,
                        suggestion=finding.suggestion,
                        is_deterministic=finding.is_deterministic,
                    )
                )

            db.commit()
        except Exception:
            db.rollback()
            raise

        loaded_review = self._load_owned_review(db, user.id, review.id)
        return self._to_detail_response(
            loaded_review,
            limitations=analysis.limitations,
            ai_notice=ai_notice,
        )

    def list_reviews(
        self,
        db: Session,
        user: User,
        *,
        page: int = 1,
        page_size: int = 10,
        language: str | None = None,
        severity: str | None = None,
    ) -> ReviewHistoryResponse:
        """Return paginated review history scoped to the requesting user."""
        base_stmt = (
            select(CodeReview)
            .join(CodeReview.submission)
            .where(CodeSubmission.user_id == user.id)
        )

        if language:
            base_stmt = base_stmt.where(CodeSubmission.language == language.strip().lower())

        if severity:
            sev = severity.strip().lower()
            sev_column_map = {
                "critical": CodeReview.critical_count,
                "high": CodeReview.high_count,
                "medium": CodeReview.medium_count,
                "low": CodeReview.low_count,
                "info": CodeReview.info_count,
            }
            col = sev_column_map.get(sev)
            if col is not None:
                base_stmt = base_stmt.where(col > 0)

        total = db.scalar(select(func.count()).select_from(base_stmt.subquery())) or 0
        total_pages = math.ceil(total / page_size) if total > 0 else 0

        offset = (page - 1) * page_size
        rows = db.scalars(
            base_stmt.options(
                joinedload(CodeReview.submission).joinedload(CodeSubmission.project)
            )
            .order_by(CodeReview.created_at.desc())
            .offset(offset)
            .limit(page_size)
        ).all()

        return ReviewHistoryResponse(
            items=[self._to_summary_item(row) for row in rows],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )

    def get_review_detail(
        self,
        db: Session,
        user: User,
        review_id: UUID,
    ) -> ReviewDetailResponse:
        """Return full stored review details after verifying ownership."""
        review = self._load_owned_review(db, user.id, review_id)
        return self._to_detail_response(review)

    def delete_review(
        self,
        db: Session,
        user: User,
        review_id: UUID,
    ) -> DeleteReviewResponse:
        """Delete a review record owned by the requesting user."""
        review = self._load_owned_review(db, user.id, review_id)
        try:
            db.delete(review)
            db.commit()
        except Exception:
            db.rollback()
            raise
        return DeleteReviewResponse(deleted=True, review_id=review_id)

    def get_dashboard_metrics(
        self,
        db: Session,
        user: User,
    ) -> DashboardMetricsResponse:
        """Calculate real dashboard statistics directly from stored DB records."""
        agg_row = db.execute(
            select(
                func.count(CodeReview.id),
                func.coalesce(func.sum(CodeReview.total_findings), 0),
                func.coalesce(func.sum(CodeReview.critical_count), 0),
                func.coalesce(func.sum(CodeReview.high_count), 0),
                func.coalesce(func.sum(CodeReview.medium_count), 0),
                func.coalesce(func.sum(CodeReview.low_count), 0),
                func.coalesce(func.sum(CodeReview.info_count), 0),
            )
            .join(CodeReview.submission)
            .where(CodeSubmission.user_id == user.id)
        ).one()

        total_submissions = (
            db.scalar(
                select(func.count(CodeSubmission.id)).where(
                    CodeSubmission.user_id == user.id
                )
            )
            or 0
        )

        lang_rows = db.execute(
            select(CodeSubmission.language, func.count(CodeReview.id))
            .join(CodeReview, CodeReview.submission_id == CodeSubmission.id)
            .where(CodeSubmission.user_id == user.id)
            .group_by(CodeSubmission.language)
        ).all()
        language_breakdown = {lang: int(cnt) for lang, cnt in lang_rows}

        recent_rows = db.scalars(
            select(CodeReview)
            .join(CodeReview.submission)
            .where(CodeSubmission.user_id == user.id)
            .options(joinedload(CodeReview.submission).joinedload(CodeSubmission.project))
            .order_by(CodeReview.created_at.desc())
            .limit(5)
        ).all()

        trend_rows = db.execute(
            select(CodeReview.created_at, CodeReview.total_findings)
            .join(CodeReview.submission)
            .where(CodeSubmission.user_id == user.id)
            .order_by(CodeReview.created_at.asc())
        ).all()

        daily_buckets: dict[str, list[int]] = defaultdict(lambda: [0, 0])
        for created_at, findings_cnt in trend_rows:
            day_key = created_at.date().isoformat()
            daily_buckets[day_key][0] += 1
            daily_buckets[day_key][1] += int(findings_cnt or 0)

        daily_trends = [
            DailyReviewTrend(
                date=day,
                review_count=counts[0],
                issue_count=counts[1],
            )
            for day, counts in sorted(daily_buckets.items())[-14:]
        ]

        return DashboardMetricsResponse(
            total_reviews=int(agg_row[0] or 0),
            total_submissions=int(total_submissions),
            total_issues=int(agg_row[1] or 0),
            critical_findings=int(agg_row[2] or 0),
            high_findings=int(agg_row[3] or 0),
            medium_findings=int(agg_row[4] or 0),
            low_findings=int(agg_row[5] or 0),
            info_findings=int(agg_row[6] or 0),
            language_breakdown=language_breakdown,
            recent_reviews=[self._to_summary_item(r) for r in recent_rows],
            daily_trends=daily_trends,
        )

    @staticmethod
    def _resolve_or_create_project(
        db: Session,
        user_id: UUID,
        project_name: str | None,
    ) -> Project | None:
        if not project_name:
            return None
        existing = db.scalar(
            select(Project).where(
                Project.user_id == user_id,
                Project.name == project_name,
            )
        )
        if existing is not None:
            return existing
        project = Project(user_id=user_id, name=project_name)
        db.add(project)
        db.flush()
        return project

    @staticmethod
    def _load_owned_review(db: Session, user_id: UUID, review_id: UUID) -> CodeReview:
        review = db.scalar(
            select(CodeReview)
            .where(CodeReview.id == review_id)
            .options(
                joinedload(CodeReview.submission).joinedload(CodeSubmission.project),
                joinedload(CodeReview.findings),
                joinedload(CodeReview.generated_tests),
            )
        )
        if review is None:
            raise ResourceNotFoundError(f"Code review '{review_id}' was not found.")
        if review.submission.user_id != user_id:
            raise ForbiddenError("You do not have permission to access this code review.")
        return review

    @staticmethod
    def _highest_severity(review: CodeReview) -> str:
        if review.critical_count > 0:
            return SeverityLevel.CRITICAL.value
        if review.high_count > 0:
            return SeverityLevel.HIGH.value
        if review.medium_count > 0:
            return SeverityLevel.MEDIUM.value
        if review.low_count > 0:
            return SeverityLevel.LOW.value
        if review.info_count > 0:
            return SeverityLevel.INFO.value
        return "none"

    def _to_summary_item(self, review: CodeReview) -> ReviewSummaryItem:
        sub = review.submission
        return ReviewSummaryItem(
            review_id=review.id,
            submission_id=sub.id,
            filename=sub.filename,
            language=sub.language,
            project_name=sub.project.name if sub.project else None,
            status=review.status,
            syntax_valid=review.syntax_valid,
            ai_used=review.ai_used,
            ai_model=review.ai_model,
            total_findings=review.total_findings,
            critical_count=review.critical_count,
            high_count=review.high_count,
            medium_count=review.medium_count,
            low_count=review.low_count,
            info_count=review.info_count,
            highest_severity=self._highest_severity(review),
            created_at=review.created_at,
        )

    @staticmethod
    def _to_detail_response(
        review: CodeReview,
        *,
        limitations: list[str] | None = None,
        ai_notice: str | None = None,
    ) -> ReviewDetailResponse:
        sub = review.submission
        findings = [
            AnalysisFinding(
                source_tool=f.source_tool,
                category=FindingCategory(f.category),
                severity=SeverityLevel(f.severity),
                line_number=f.line_number,
                column_number=f.column_number,
                end_line_number=f.end_line_number,
                rule_id=f.rule_id,
                message=f.message,
                suggestion=f.suggestion,
                is_deterministic=f.is_deterministic,
            )
            for f in review.findings
        ]

        complexity = ComplexitySummary.model_validate(review.complexity_summary)
        tools = [ToolExecutionStatus.model_validate(t) for t in review.tool_statuses]
        tests = [
            GeneratedTestPreview(
                id=t.id,
                test_code=t.test_code,
                validation_status=t.validation_status,
                execution_report=t.execution_report,
                created_at=t.created_at,
            )
            for t in review.generated_tests
        ]

        default_limitations = limitations or [
            "Static analysis detects syntactic, stylistic, and known rule-based anti-patterns; it cannot detect every logical bug or verify runtime business correctness.",
            "Big-O time and space estimates are static AST heuristics and assume linear loop bounds unless proven otherwise.",
        ]

        return ReviewDetailResponse(
            review_id=review.id,
            submission_id=sub.id,
            filename=sub.filename,
            language=sub.language,
            project_name=sub.project.name if sub.project else None,
            source_code=sub.source_code,
            code_hash=sub.code_hash,
            line_count=sub.line_count,
            byte_size=sub.byte_size,
            status=review.status,
            syntax_valid=review.syntax_valid,
            ai_used=review.ai_used,
            ai_model=review.ai_model,
            ai_summary=review.ai_summary,
            ai_feedback=(
                AIReviewFeedback.model_validate(review.ai_feedback)
                if review.ai_feedback is not None
                else None
            ),
            ai_notice=ai_notice,
            total_findings=review.total_findings,
            severity_counts={
                "critical": review.critical_count,
                "high": review.high_count,
                "medium": review.medium_count,
                "low": review.low_count,
                "info": review.info_count,
            },
            findings=findings,
            complexity=complexity,
            tools=tools,
            limitations=default_limitations,
            generated_tests=tests,
            created_at=review.created_at,
            updated_at=review.updated_at,
        )
