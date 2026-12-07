# Security Architecture & Threat Model

> **Status:** Security baseline established in Phase 0; controls will be implemented alongside each corresponding phase.

## 1. Core Security Principle

**All user-submitted source code, file uploads, stack traces, and LLM outputs are untrusted input.**

---

## 2. Planned Controls by Threat Category

| Threat | Planned Mitigation | Target Phase |
| :--- | :--- | :--- |
| **Remote Code Execution (RCE)** | Never use `eval()`, `exec()`, or unsandboxed `subprocess` on submitted code. Implemented `DockerSandboxRunner` using `--network=none`, `--read-only` rootfs + bounded `/tmp` tmpfs, `--cpus`/`--memory`/`--pids-limit=64`, `--user 65534:65534`, `--cap-drop=ALL`, `--security-opt=no-new-privileges:true`, read-only workspace mount, and timeout container kill (`docker rm -f`). | Phase 5 (Implemented) |
| **Oversized Payloads / DoS** | Enforce `MAX_CODE_SIZE_BYTES` and `MAX_UPLOAD_SIZE_BYTES` at request validation and middleware layers; enforce Ollama response size & timeout caps. | Phase 1 & 4 |
| **Path Traversal on File Upload** | Never trust client filenames on disk. Validate allowed extensions (`.py` initially), inspect content as UTF-8 text in memory or store under generated UUID names. | Phase 1 |
| **Prompt Injection / Hallucinated Output** | Separate system instructions from untrusted code blocks in prompts; validate all AI responses against strict Pydantic JSON schemas; label AI findings separately from deterministic findings; never auto-apply AI code edits. | Phase 4 |
| **Secret Leakage** | Store credentials only in `.env` (gitignored); redact sensitive env/config values from logs and error responses; return generic internal error messages in production mode. | Phase 0 & 1 |
| **SQL Injection** | Use SQLAlchemy parameterized ORM queries exclusively; never interpolate user input into raw SQL strings. | Phase 3 (Implemented) |
| **API Abuse / Burst Traffic** | Configurable sliding-window rate limiter (`SlidingWindowRateLimiter`) returning HTTP `429` + `Retry-After` header. | Phase 7 (Implemented) |

---

## 3. Known Limitations (Documented Honestly)

- **Static Analysis Scope:** AST, Ruff, and Semgrep detect syntactic, stylistic, and known vulnerability patterns—they cannot prove total functional correctness or catch every logic bug.
- **Fallback Without Docker:** If Docker daemon is unavailable locally, the platform will perform Python syntax and AST test-structure validation only, refusing unsafe host execution.
- **Single-User / Local Auth Scope:** Initial local deployment prioritizes core analysis workflows; authentication and per-user ownership boundaries will be documented and enforced as user models are introduced in Phase 3.
