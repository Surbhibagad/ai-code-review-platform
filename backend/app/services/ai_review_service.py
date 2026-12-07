"""Service running structured AI code reviews with strict JSON validation and fallback."""

from dataclasses import dataclass

from app.ai.base import AIProvider
from app.ai.json_utils import validate_structured_model
from app.ai.prompts import build_code_review_prompts
from app.core.config import Settings
from app.core.exceptions import AIResponseValidationError, AIServiceUnavailableError
from app.core.logging import get_logger
from app.schemas.ai import AIReviewFeedback
from app.schemas.analysis import AnalysisFinding, ComplexitySummary

logger = get_logger(__name__)


@dataclass(slots=True)
class AIReviewOutcome:
    """Result of attempting an AI-assisted review, including fallback notices."""

    feedback: AIReviewFeedback | None
    ai_used: bool
    ai_model: str | None
    notice: str | None = None


class AIReviewService:
    """Generates and validates AI review feedback using static analysis as context."""

    def __init__(self, settings: Settings, provider: AIProvider) -> None:
        self._settings = settings
        self._provider = provider

    def review_with_fallback(
        self,
        *,
        source_code: str,
        language: str,
        filename: str,
        syntax_valid: bool,
        static_findings: list[AnalysisFinding],
        complexity: ComplexitySummary,
    ) -> AIReviewOutcome:
        """Run AI review when enabled and reachable; degrade cleanly on any AI failure."""
        if not self._settings.ai_enabled:
            return AIReviewOutcome(
                feedback=None,
                ai_used=False,
                ai_model=None,
                notice="AI review skipped because AI_ENABLED is false. Deterministic static analysis completed.",
            )

        if not syntax_valid:
            return AIReviewOutcome(
                feedback=None,
                ai_used=False,
                ai_model=None,
                notice="AI review skipped because source code contains Python syntax errors. Fix syntax errors first.",
            )

        system_prompt, user_prompt = build_code_review_prompts(
            source_code=source_code,
            language=language,
            filename=filename,
            static_findings=static_findings,
            complexity=complexity,
        )

        try:
            raw_json = self._provider.generate_json(
                system_prompt=system_prompt,
                user_prompt=user_prompt,
            )
            validated = validate_structured_model(raw_json, AIReviewFeedback)
            return AIReviewOutcome(
                feedback=validated,
                ai_used=True,
                ai_model=self._provider.model_name,
                notice=None,
            )
        except AIServiceUnavailableError as exc:
            logger.warning("AI review fallback (unavailable): %s", exc.message)
            return AIReviewOutcome(
                feedback=None,
                ai_used=False,
                ai_model=None,
                notice=f"AI service unavailable ({exc.message}). Deterministic static analysis completed.",
            )
        except AIResponseValidationError as exc:
            logger.warning("AI review fallback (invalid output): %s", exc.message)
            return AIReviewOutcome(
                feedback=None,
                ai_used=False,
                ai_model=None,
                notice=f"AI response rejected by safety/schema validation ({exc.message}). Deterministic static analysis completed.",
            )
