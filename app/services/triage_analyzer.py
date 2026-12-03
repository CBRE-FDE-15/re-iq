"""OpenAI-backed structured maintenance request analysis."""

from __future__ import annotations

import html
import logging
import time

from openai import (
    APIConnectionError,
    APITimeoutError,
    InternalServerError,
    OpenAI,
    OpenAIError,
    RateLimitError,
)
from pydantic import ValidationError
from tenacity import (
    RetryCallState,
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from app.config import get_settings, setup_logging
from app.exceptions import (
    InvalidRequestError,
    LLMRefusalError,
    LLMServiceError,
)
from app.prompts.triage_prompts import (
    PROMPT_VERSION,
    TRIAGE_SYSTEM_PROMPT,
    build_triage_user_message,
)
from app.schemas import MaintenanceRequestAnalysis, MaintenanceRequestInput

logger = logging.getLogger(__name__)
_RETRYABLE_ERRORS = (
    APIConnectionError,
    APITimeoutError,
    InternalServerError,
    RateLimitError,
)


def _log_retry(retry_state: RetryCallState) -> None:
    outcome = retry_state.outcome
    error = outcome.exception() if outcome is not None else None
    logger.warning(
        "Retrying maintenance triage after transient API failure; "
        "attempt=%d error_type=%s",
        retry_state.attempt_number,
        type(error).__name__ if error is not None else "unknown",
    )


@retry(
    retry=retry_if_exception_type(_RETRYABLE_ERRORS),
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=8),
    before_sleep=_log_retry,
    reraise=True,
)
def _call_openai_parse(
    client: OpenAI,
    model: str,
    user_message: str,
) -> object:
    """Make one Structured Outputs request; retry policy is applied by Tenacity."""
    return client.beta.chat.completions.parse(
        model=model,
        messages=[
            {"role": "system", "content": TRIAGE_SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ],
        response_format=MaintenanceRequestAnalysis,
        temperature=0,
    )


def analyze_maintenance_request(raw_text: str) -> MaintenanceRequestAnalysis:
    """Extract validated maintenance request details using bounded API retries."""
    try:
        request = MaintenanceRequestInput(raw_text=raw_text)
    except ValidationError as exc:
        raise InvalidRequestError(
            "Maintenance request must be non-empty and no longer than 4000 characters."
        ) from exc

    settings = get_settings()
    setup_logging(settings.log_level)
    user_message = build_triage_user_message(
        html.escape(request.raw_text, quote=False)
    )
    started_at = time.perf_counter()

    try:
        client = OpenAI(
            api_key=settings.openai_api_key,
            timeout=settings.request_timeout,
        )
        response = _call_openai_parse.retry_with(
            stop=stop_after_attempt(max(1, settings.max_retries))
        )(client, settings.openai_model, user_message)
    except (OpenAIError, ValidationError) as exc:
        elapsed = time.perf_counter() - started_at
        logger.error(
            "Maintenance triage failed; prompt_version=%s latency_ms=%.2f "
            "error_type=%s",
            PROMPT_VERSION,
            elapsed * 1000,
            type(exc).__name__,
        )
        raise LLMServiceError(
            "The maintenance analysis service failed. Please try again."
        ) from exc

    elapsed = time.perf_counter() - started_at
    usage = response.usage
    parsed_result = (
        response.choices[0].message.parsed if response.choices else None
    )
    logger.info(
        "Maintenance triage response received; prompt_version=%s model=%s latency_ms=%.2f "
        "prompt_tokens=%s completion_tokens=%s total_tokens=%s "
        "category=%s needs_clarification=%s",
        PROMPT_VERSION,
        settings.openai_model,
        elapsed * 1000,
        usage.prompt_tokens if usage is not None else "unavailable",
        usage.completion_tokens if usage is not None else "unavailable",
        usage.total_tokens if usage is not None else "unavailable",
        parsed_result.category if parsed_result is not None else "unavailable",
        (
            parsed_result.needs_clarification
            if parsed_result is not None
            else "unavailable"
        ),
    )

    if not response.choices:
        logger.warning("Maintenance triage returned no response choices.")
        raise LLMRefusalError("The model returned no maintenance analysis.")

    message = response.choices[0].message
    if message.refusal:
        logger.warning("The model refused to analyze the maintenance request.")
        raise LLMRefusalError("The model refused to analyze this request.")
    if message.parsed is None:
        logger.warning("Maintenance triage returned no structured analysis.")
        raise LLMRefusalError("The model returned no structured maintenance analysis.")

    return message.parsed
