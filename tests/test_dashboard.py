from pathlib import Path

from streamlit.testing.v1 import AppTest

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
