# RE-IQ | Smart Maintenance Triage Lens (Day 02)

Streamlit dashboard for analyzing commercial real estate maintenance requests.
The LLM extracts validated facts; human managers and deterministic rules remain
responsible for dispatch.

## Day 02 architecture

- `app/config.py` loads and validates environment settings and configures console
  and rotating file logging.
- `app/schemas.py` defines strict Pydantic request and analysis contracts.
- `app/prompts/` contains versioned system and user prompts.
- `app/services/` orchestrates structured LLM extraction with bounded transient
  retries. Deterministic business rules remain separate from LLM output.
- `app/exceptions.py` defines the application exception hierarchy.
- `frontend/` contains the Streamlit dashboard; `tests/` contains deterministic
  mocked Pytest coverage.
- Operational logs are written to `logs/reiq.log`; credentials and request PII
  must not be logged.

## Windows PowerShell setup

Run commands from the project directory:

```powershell
Set-Location C:\Projects\re-iq
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
if (-not (Test-Path .env)) { Copy-Item .env.example .env }
```

Edit `.env` and replace the example API key placeholder with a valid key. Never
commit `.env`.

### Environment configuration

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `OPENAI_API_KEY` | Yes | None | OpenAI API credential; keep it private. |
| `OPENAI_MODEL` | No | `gpt-4o-mini` | Model used for structured maintenance extraction. |
| `OPENAI_MAX_RETRIES` | No | `3` | Maximum total attempts for transient API errors. |
| `OPENAI_TIMEOUT_SECONDS` | No | `30.0` | Per-request API timeout in seconds. |
| `LOG_LEVEL` | No | `INFO` | Python logging level, such as `DEBUG`, `INFO`, or `WARNING`. |

## Run the dashboard

```powershell
Set-Location C:\Projects\re-iq
.\.venv\Scripts\Activate.ps1
streamlit run frontend\dashboard.py
```

Alternatively, run Streamlit as a Python module:

```powershell
python -m streamlit run frontend\dashboard.py
```

Use the sidebar ticket scenarios or enter a request, then select **Analyze
Maintenance Request**. The **System & Telemetry Status** expander displays the
active model, prompt version, retry setting, and recent application log lines.

## Run tests

```powershell
Set-Location C:\Projects\re-iq
.\.venv\Scripts\Activate.ps1
python -m pytest -q
```

Tests use mocked AI calls and do not require live credentials or network access.

## Git branching workflow

Create one focused branch per approved task and submit it for review before
merging:

```powershell
git switch main
git pull --ff-only
git switch -c feat/day-02-short-description
git add .
git commit -m "Describe the focused change"
git push -u origin feat/day-02-short-description
```

Open a pull request from the pushed branch, run the test suite, and merge only
after review. Never stage or commit `.env`, logs, or other credentials.
