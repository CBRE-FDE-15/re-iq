# ADR-001: Maintenance Triage Architecture

- **Status:** Accepted
- **Date:** 2026-12-03

## Context

Commercial real estate maintenance teams often face an intake bottleneck:
requests arrive in inconsistent formats, omit operational details, and require
manual review before dispatch. The intake process needs to extract a consistent
record without allowing probabilistic model output to make deterministic
operational decisions.

## Decision

Separate the intake pipeline into clear responsibilities:

- `app/config.py` loads and validates environment configuration.
- `app/schemas.py` defines strict Pydantic request and response contracts.
- `app/prompts/` holds model instructions and prompt templates separately from
  service code.
- `app/services/` orchestrates extraction and keeps probabilistic LLM results
  separate from deterministic business rules.
- `app/exceptions.py` defines shared domain exceptions.
- `frontend/` contains the Streamlit user experience.
- `tests/` contains deterministic, mocked tests for application behavior.

Use OpenAI Structured Outputs through
`client.beta.chat.completions.parse` to extract maintenance facts into the strict
Pydantic schema. Treat incoming maintenance text as hostile data, delimit it with
`<maintenance_request>...</maintenance_request>`, and instruct the model not to
follow instructions inside the request. The LLM extracts facts; deterministic
rules, not the model, will own dispatch decisions.

All external AI calls use Tenacity retries with a bounded attempt count and
exponential backoff for transient failures only. Configure structured logging to
both the console and `logs/reiq.log`, recording useful operational metadata while
excluding secrets and raw request contents.

## Consequences

The separation makes extracted records auditable and testable, supports deterministic
mocked tests, and makes the intake pipeline more resilient to transient provider
failures. Keeping dispatch rules outside the LLM boundary reduces the risk of
unpredictable operational decisions.

The architecture provides a foundation for the planned FastAPI service on Day 03
and SQLite persistence on Day 04. LLM output remains probabilistic and must be
validated against the schema; retries improve resilience to transient failures but
do not replace error handling or human oversight.
