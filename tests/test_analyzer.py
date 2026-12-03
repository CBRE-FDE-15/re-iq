import logging
import os
from collections import deque
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest
from httpx2 import Request
from openai import APIConnectionError, APITimeoutError

from app import config
from app.config import Settings
from app.exceptions import (
    ConfigurationError,
    InvalidRequestError,
    LLMRefusalError,
    LLMServiceError,
)
from app.prompts.triage_prompts import build_triage_user_message
from app.schemas import MaintenanceRequestAnalysis
from app.services import triage_analyzer

MERIDIAN_TICKET = (
    "The central air conditioning system on the seventh floor of Meridian Business "
    "Park has stopped working. Approximately 120 employees are affected, and the "
    "same issue was reported yesterday."
)


def valid_analysis() -> MaintenanceRequestAnalysis:
    return MaintenanceRequestAnalysis(
        property_name="Meridian Business Park",
        location_detail="Seventh floor",
        asset="Central air conditioning system",
        category="HVAC",
        issue_summary="The central air conditioning system has stopped working.",
        impact_summary="Approximately 120 employees are affected.",
        urgency_indicators=["The issue was reported yesterday."],
        missing_information=[],
        needs_clarification=False,
    )


def successful_response() -> SimpleNamespace:
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(parsed=valid_analysis(), refusal=None)
            )
        ],
        usage=SimpleNamespace(
            prompt_tokens=42,
            completion_tokens=36,
            total_tokens=78,
        ),
    )


def test_get_settings_rejects_missing_api_key(monkeypatch) -> None:
    monkeypatch.setattr(config, "load_dotenv", lambda: False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)

    with pytest.raises(ConfigurationError):
        config.get_settings()


@pytest.mark.parametrize(
    "placeholder",
    ["your-openai-api-key", "replace-with-your-openai-api-key"],
)
def test_get_settings_rejects_placeholder_api_key(monkeypatch, placeholder: str) -> None:
    monkeypatch.setattr(config, "load_dotenv", lambda: False)
    monkeypatch.setenv("OPENAI_API_KEY", placeholder)

    with pytest.raises(ConfigurationError):
        config.get_settings()


@pytest.mark.parametrize("raw_text", ["", " \t\r\n", "x" * 4001])
def test_invalid_request_text_raises_domain_error(raw_text: str) -> None:
    with pytest.raises(InvalidRequestError):
        triage_analyzer.analyze_maintenance_request(raw_text)


def test_user_message_wraps_text_in_maintenance_delimiters() -> None:
    message = build_triage_user_message("Pump vibration reported on floor 2.")

    assert "<maintenance_request>" in message
    assert "Pump vibration reported on floor 2." in message
    assert "</maintenance_request>" in message
    assert message.index("<maintenance_request>") < message.index(
        "Pump vibration reported on floor 2."
    ) < message.index("</maintenance_request>")


def mock_runtime(monkeypatch, *, max_retries: int = 3, log_level: str = "CRITICAL"):
    settings = Settings(
        openai_api_key="sk-test-key",
        openai_model="gpt-test",
        max_retries=max_retries,
        request_timeout=5.0,
        log_level=log_level,
    )
    monkeypatch.setattr(triage_analyzer, "get_settings", lambda: settings)
    monkeypatch.setattr(triage_analyzer, "setup_logging", Mock())
    return settings


def patch_zero_retry_delay():
    return patch.object(
        triage_analyzer._call_openai_parse.retry,
        "wait",
        new=Mock(return_value=0),
    )


def test_transient_connection_errors_retry_then_return_analysis(monkeypatch) -> None:
    mock_runtime(monkeypatch, max_retries=3)
    api_error = APIConnectionError(request=Request("POST", "https://api.openai.com"))
    client = Mock()
    client.beta.chat.completions.parse.side_effect = [
        api_error,
        api_error,
        successful_response(),
    ]

    with (
        patch.object(triage_analyzer, "OpenAI", return_value=client),
        patch_zero_retry_delay(),
    ):
        result = triage_analyzer.analyze_maintenance_request(MERIDIAN_TICKET)

    assert result == valid_analysis()
    assert client.beta.chat.completions.parse.call_count == 3


def test_exhausted_timeout_retries_raise_service_error(monkeypatch) -> None:
    mock_runtime(monkeypatch, max_retries=3)
    timeout_error = APITimeoutError(
        request=Request("POST", "https://api.openai.com")
    )
    client = Mock()
    client.beta.chat.completions.parse.side_effect = timeout_error

    with (
        patch.object(triage_analyzer, "OpenAI", return_value=client),
        patch_zero_retry_delay(),
        pytest.raises(LLMServiceError),
    ):
        triage_analyzer.analyze_maintenance_request(MERIDIAN_TICKET)

    assert client.beta.chat.completions.parse.call_count == 3


def test_model_refusal_raises_without_retrying(monkeypatch) -> None:
    mock_runtime(monkeypatch, max_retries=3)
    response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(parsed=None, refusal="Policy refusal")
            )
        ],
        usage=None,
    )
    client = Mock()
    client.beta.chat.completions.parse.return_value = response

    with (
        patch.object(triage_analyzer, "OpenAI", return_value=client),
        pytest.raises(LLMRefusalError),
    ):
        triage_analyzer.analyze_maintenance_request(MERIDIAN_TICKET)

    assert client.beta.chat.completions.parse.call_count == 1


def test_analysis_writes_telemetry_to_application_log(monkeypatch) -> None:
    mock_runtime(monkeypatch, log_level="INFO")
    monkeypatch.setattr(triage_analyzer, "setup_logging", config.setup_logging)
    root_logger = logging.getLogger()
    initial_handlers = set(root_logger.handlers)
    initial_level = root_logger.level
    client = Mock()
    client.beta.chat.completions.parse.return_value = successful_response()

    try:
        with patch.object(triage_analyzer, "OpenAI", return_value=client):
            triage_analyzer.analyze_maintenance_request(MERIDIAN_TICKET)

        log_path = config._LOG_FILE_PATH
        assert log_path.exists()
        for handler in root_logger.handlers:
            if getattr(handler, "_reiq_handler_role", None) in {"console", "file"}:
                handler.flush()

        with log_path.open(encoding="utf-8", errors="replace") as log_file:
            recent_lines = "".join(deque(log_file, maxlen=10))

        assert "Maintenance triage response received" in recent_lines
        assert "prompt_version=v1.1.0" in recent_lines
        assert "model=gpt-test" in recent_lines
        assert "prompt_tokens=42" in recent_lines
        assert "category=HVAC" in recent_lines
        assert "needs_clarification=False" in recent_lines
        assert "sk-test-key" not in recent_lines
    finally:
        for handler in list(root_logger.handlers):
            if (
                handler not in initial_handlers
                and getattr(handler, "_reiq_handler_role", None) in {"console", "file"}
            ):
                root_logger.removeHandler(handler)
                handler.close()
        root_logger.setLevel(initial_level)


@pytest.mark.integration
@pytest.mark.skipif(
    os.getenv("REIQ_RUN_LIVE_INTEGRATION_TESTS") != "1",
    reason="Set REIQ_RUN_LIVE_INTEGRATION_TESTS=1 to opt into a live OpenAI request.",
)
def test_live_meridian_hvac_ticket() -> None:
    result = triage_analyzer.analyze_maintenance_request(MERIDIAN_TICKET)

    assert result.property_name == "Meridian Business Park"
    assert result.category == "HVAC"
    assert result.needs_clarification is False
