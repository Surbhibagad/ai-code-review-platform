# Amazon SDE-I Interview Preparation Guide

This document tracks the core Computer Science & Software Engineering concepts, design trade-offs, and interview questions covered at each phase of building the platform.

---

## Phase 0: Project Architecture & Engineering Foundations

### Concepts Covered
1. **Separation of Concerns & Layered Architecture:** Why HTTP routing (`api/`), business orchestration (`services/`), analysis engines (`analyzers/`), AI adapters (`ai/`), and persistence (`models/`/`database/`) live in separate packages.
2. **Dependency Inversion & Strategy Pattern (SOLID):** Designing `analyzers/` and `ai/` behind abstract interfaces so Python can be extended with Java/C++ and Ollama can be swapped or mocked in tests.
3. **Graceful Degradation & Fault Tolerance:** Designing around optional dependencies (Ollama, Docker) so core static analysis remains available when local AI or container runtimes are offline.
4. **Environment Isolation & Configuration Management:** Why Python virtual environments (`backend/.venv`) prevent dependency conflicts and why secrets belong in `.env` (excluded by `.gitignore`) rather than source control.

### Sample Interview Questions (Phase 0)
1. **System Design:** *Why did you build a modular monolith instead of splitting the static analyzer, AI engine, and test runner into separate microservices?*
2. **Security:** *Your platform accepts arbitrary Python code from users. What is the biggest security risk if you execute that code to run generated unit tests, and how does your architecture prevent it?*
3. **Reliability:** *How does your system behave if the local LLM service (Ollama) crashes or times out? How do you avoid cascading failures?*
4. **SOLID Principles:** *Suppose tomorrow your manager asks you to add Java static analysis support. Which layers change, and how did your folder/module boundaries minimize risk to existing Python analysis code?*
5. **DevOps & Reproducibility:** *Why do we commit `.env.example` and `requirements.txt` to Git, while ignoring `.env` and `.venv/`?*
