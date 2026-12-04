# Database Schema Design (Implemented in Phase 3)

> **Status:** Implemented via SQLAlchemy 2.0 ORM (`backend/app/models/`) and Alembic migration `0001_initial_schema` (`backend/alembic/versions/0001_initial_schema.py`). Portable across PostgreSQL (`UUID` + `JSONB`) and SQLite (for fast unit/integration tests).

## Entity-Relationship Diagram

```mermaid
erDiagram
    USERS ||--o{ PROJECTS : owns
    USERS ||--o{ CODE_SUBMISSIONS : submits
    USERS ||--o{ DEBUGGING_SESSIONS : debugs
    PROJECTS ||--o{ CODE_SUBMISSIONS : groups
    CODE_SUBMISSIONS ||--o{ CODE_REVIEWS : generates
    CODE_SUBMISSIONS ||--o{ DEBUGGING_SESSIONS : links
    CODE_SUBMISSIONS ||--o{ GENERATED_TESTS : tests
    CODE_REVIEWS ||--o{ REVIEW_FINDINGS : contains
    CODE_REVIEWS ||--o{ GENERATED_TESTS : informs

    USERS {
        uuid id PK
        string email UK
        string full_name
        string password_hash
        boolean is_active
        timestamp created_at
        timestamp updated_at
    }

    PROJECTS {
        uuid id PK
        uuid user_id FK
        string name
        text description
        timestamp created_at
        timestamp updated_at
    }

    CODE_SUBMISSIONS {
        uuid id PK
        uuid user_id FK
        uuid project_id FK
        string language
        string filename
        text source_code
        string code_hash
        integer line_count
        integer byte_size
        timestamp created_at
        timestamp updated_at
    }

    CODE_REVIEWS {
        uuid id PK
        uuid submission_id FK
        string status
        boolean syntax_valid
        boolean ai_used
        string ai_model
        integer total_findings
        integer critical_count
        integer high_count
        integer medium_count
        integer low_count
        integer info_count
        jsonb complexity_summary
        jsonb tool_statuses
        jsonb ai_feedback
        text ai_summary
        timestamp created_at
        timestamp updated_at
    }

    REVIEW_FINDINGS {
        uuid id PK
        uuid review_id FK
        string source_tool
        string category
        string severity
        integer line_number
        integer column_number
        integer end_line_number
        string rule_id
        text message
        text suggestion
        boolean is_deterministic
        timestamp created_at
    }

    DEBUGGING_SESSIONS {
        uuid id PK
        uuid user_id FK
        uuid submission_id FK
        string language
        string error_type
        text error_message
        text stack_trace
        jsonb analysis_result
        boolean ai_used
        timestamp created_at
        timestamp updated_at
    }

    GENERATED_TESTS {
        uuid id PK
        uuid submission_id FK
        uuid review_id FK
        text test_code
        string validation_status
        jsonb execution_report
        timestamp created_at
        timestamp updated_at
    }
```

## Constraints, Indexes & Security

- **Password Safety:** `users.password_hash` stores salted `bcrypt` hashes (`rounds=12`); plaintext passwords are never persisted or returned.
- **Uniqueness & Check Constraints:**
  - `users.email` unique index.
  - `uq_projects_user_name (user_id, name)` unique constraint.
  - `code_submissions.line_count >= 1`, `code_submissions.byte_size >= 1`, `code_reviews.total_findings >= 0`.
- **Cascading Integrity:** `ON DELETE CASCADE` from `users -> code_submissions -> code_reviews -> review_findings` ensures deleting a review or submission leaves zero orphaned findings.
- **Query Performance Indexes:**
  - `ix_code_reviews_created_at_desc (created_at)` for paginated history ordering.
  - `ix_review_findings_review_severity (review_id, severity)` for severity filtering.
  - `ix_code_submissions_user_created (user_id, created_at)` for user-scoped queries.
