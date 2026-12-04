# Database Schema Design (Planned for Phase 3)

> **Status:** Design blueprint only. PostgreSQL models and Alembic migrations will be implemented in **Phase 3**.

## Planned Entity-Relationship Overview

```mermaid
erDiagram
    USERS ||--o{ PROJECTS : owns
    PROJECTS ||--o{ CODE_SUBMISSIONS : contains
    USERS ||--o{ CODE_SUBMISSIONS : submits
    CODE_SUBMISSIONS ||--o{ CODE_REVIEWS : generates
    CODE_REVIEWS ||--o{ REVIEW_FINDINGS : has
    CODE_SUBMISSIONS ||--o{ DEBUGGING_SESSIONS : debugs
    CODE_SUBMISSIONS ||--o{ GENERATED_TESTS : tests

    USERS {
        uuid id PK
        string email UK
        string password_hash
        timestamp created_at
        timestamp updated_at
    }

    PROJECTS {
        uuid id PK
        uuid user_id FK
        string name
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
        timestamp created_at
        timestamp updated_at
    }

    CODE_REVIEWS {
        uuid id PK
        uuid submission_id FK
        string status
        boolean ai_used
        string ai_model
        jsonb complexity_summary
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
        string rule_id
        text message
        text suggestion
        boolean is_deterministic
        timestamp created_at
    }

    DEBUGGING_SESSIONS {
        uuid id PK
        uuid submission_id FK
        string error_type
        text error_message
        text stack_trace
        jsonb analysis_result
        timestamp created_at
    }

    GENERATED_TESTS {
        uuid id PK
        uuid submission_id FK
        text test_code
        string validation_status
        jsonb execution_report
        timestamp created_at
        timestamp updated_at
    }
```

### Indexing & Integrity Strategy (Planned)
- Foreign keys with `ON DELETE CASCADE` where child artifacts belong strictly to a review or submission.
- Composite/B-tree indexes on `code_reviews(created_at DESC)`, `review_findings(review_id, severity)`, and `code_submissions(user_id, created_at DESC)` to support fast paginated history and dashboard aggregation queries.
- Never store plaintext passwords (`password_hash` only using `bcrypt` / `argon2`).
