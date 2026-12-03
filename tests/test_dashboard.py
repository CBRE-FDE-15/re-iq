from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from app import config
from app.config import Settings
from app.exceptions import (
    ConfigurationError,
    InvalidRequestError,
    LLMRefusalError,
    LLMServiceError,
)
from app.services import triage_analyzer

DASHBOARD_PATH = Path(__file__).parents[1] / "frontend" / "dashboard.py"


def test_scenario_buttons_load_their_ticket_text() -> None:
    app = AppTest.from_file(str(DASHBOARD_PATH)).run()
    expected_phrases = (
        "Meridian Business Park",
        "Skyline Commercial Tower",
        "pantry washroom",
        "Nexus Retail Plaza",
    )

    for index, phrase in enumerate(expected_phrases):
        app.button(key=f"scenario_{index}").click().run()
        assert phrase in app.text_area(key="maintenance_request_text").value
        assert not app.exception


def test_empty_request_shows_an_alert_without_calling_the_analyzer() -> None:
    app = AppTest.from_file(str(DASHBOARD_PATH)).run()

    app.button(key="analyze_request").click().run()

    assert app.error[0].value == "Enter a maintenance request to analyze."
    assert not app.exception


def test_system_status_expander_displays_runtime_settings(monkeypatch) -> None:
    monkeypatch.setattr(
        config,
        "get_settings",
        lambda: Settings("sk-test-key", "gpt-test", 2, 5.0, "INFO"),
    )

    app = AppTest.from_file(str(DASHBOARD_PATH)).run()

    assert any(item.label == "System & Telemetry Status" for item in app.expander)
    assert "PROMPT_VERSION: v1.1.0" in [item.value for item in app.caption]
    assert "OPENAI_MODEL: `gpt-test`" in [item.value for item in app.markdown]
    assert "MAX_RETRIES: `2`" in [item.value for item in app.markdown]
    assert not app.exception


@pytest.mark.parametrize(
    ("exception", "message"),
    [
        (
            InvalidRequestError(""),
            "Enter a non-empty maintenance request of no more than 4000 characters.",
        ),
        (
            ConfigurationError(""),
            "OpenAI configuration is incomplete. Check your local .env settings.",
        ),
        (
            LLMRefusalError(""),
            "The model could not analyze this request. Review it and try again.",
        ),
        (
            LLMServiceError(""),
            "The analysis service is unavailable. Please try again shortly.",
        ),
    ],
)
def test_domain_errors_show_specific_alerts(
    monkeypatch,
    exception: Exception,
    message: str,
) -> None:
    def fail_analysis(raw_text: str):
        assert raw_text == "A valid request."
        raise exception

    monkeypatch.setattr(
        triage_analyzer,
        "analyze_maintenance_request",
        fail_analysis,
    )
    app = AppTest.from_file(str(DASHBOARD_PATH)).run()
    app.text_area(key="maintenance_request_text").set_value("A valid request.").run()

    app.button(key="analyze_request").click().run()

    assert message in [item.value for item in app.error]
    assert not app.exception
