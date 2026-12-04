"""Database schema, cascade, constraint, Alembic migration, and security tests."""

from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import inspect
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import Settings
from app.core.exceptions import AuthenticationError
from app.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.models import (
    CodeReview,
    CodeSubmission,
    Project,
    ReviewFinding,
    User,
)


def test_alembic_upgrade_and_downgrade_roundtrip(tmp_path: Path) -> None:
    db_file = tmp_path / "alembic_test.db"
    alembic_ini = Path(__file__).resolve().parents[1] / "alembic.ini"
    cfg = Config(str(alembic_ini))
    cfg.set_main_option("script_location", str(alembic_ini.parent / "alembic"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite+pysqlite:///{db_file.as_posix()}")

    command.upgrade(cfg, "head")

    from app.database.session import create_db_engine

    engine = create_db_engine(f"sqlite+pysqlite:///{db_file.as_posix()}")
    tables = set(inspect(engine).get_table_names())
    assert {
        "users",
        "projects",
        "code_submissions",
        "code_reviews",
        "review_findings",
        "debugging_sessions",
        "generated_tests",
    }.issubset(tables)
    engine.dispose()

    command.downgrade(cfg, "base")
    engine_after = create_db_engine(f"sqlite+pysqlite:///{db_file.as_posix()}")
    tables_after = set(inspect(engine_after).get_table_names())
    assert "code_reviews" not in tables_after
    engine_after.dispose()


def test_orm_cascade_delete_and_unique_project_constraint(db_session: Session) -> None:
    user = User(email="student@example.com", password_hash=hash_password("StrongPass123!"))
    db_session.add(user)
    db_session.flush()

    proj = Project(user_id=user.id, name="algo-practice")
    db_session.add(proj)
    db_session.commit()

    dup_proj = Project(user_id=user.id, name="algo-practice")
    db_session.add(dup_proj)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()

    sub = CodeSubmission(
        user_id=user.id,
        project_id=proj.id,
        language="python",
        filename="two_sum.py",
        source_code="def two_sum():\n    return []\n",
        code_hash="a" * 64,
        line_count=2,
        byte_size=26,
    )
    db_session.add(sub)
    db_session.flush()

    review = CodeReview(
        submission_id=sub.id,
        status="completed",
        syntax_valid=True,
        ai_used=False,
        total_findings=1,
        low_count=1,
        complexity_summary={"total_functions": 1, "max_cyclomatic_complexity": 1, "average_cyclomatic_complexity": 1.0, "functions": []},
        tool_statuses=[],
    )
    db_session.add(review)
    db_session.flush()

    finding = ReviewFinding(
        review_id=review.id,
        source_tool="python_ast",
        category="unused_code",
        severity="low",
        line_number=1,
        message="Unused var",
        is_deterministic=True,
    )
    db_session.add(finding)
    db_session.commit()

    review_id = review.id
    finding_id = finding.id

    db_session.delete(sub)
    db_session.commit()

    assert db_session.get(CodeReview, review_id) is None
    assert db_session.get(ReviewFinding, finding_id) is None


def test_password_hashing_and_jwt_roundtrip(test_settings: Settings) -> None:
    hashed = hash_password("MySecretPassword99")
    assert hashed != "MySecretPassword99"
    assert verify_password("MySecretPassword99", hashed) is True
    assert verify_password("WrongPassword", hashed) is False

    user_id = User(email="jwt@example.com", password_hash=hashed).id
    from uuid import uuid4

    uid = user_id or uuid4()
    token = create_access_token(user_id=uid, email="jwt@example.com", settings=test_settings)
    claims = decode_access_token(token, test_settings)
    assert claims["sub"] == str(uid)
    assert claims["email"] == "jwt@example.com"

    with pytest.raises(AuthenticationError):
        decode_access_token(token + "tampered", test_settings)
