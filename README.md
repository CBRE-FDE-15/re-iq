# RE-IQ | Smart Maintenance Triage Lens (Day 01)

A standalone Streamlit dashboard for analyzing commercial property maintenance
requests. OpenAI Structured Outputs extracts validated facts; human managers and
deterministic rules handle dispatch in later days. The dashboard does not dispatch
work orders.

## Windows PowerShell setup

Run these commands from the project directory (`C:\Projects\re-iq`). Create a
virtual environment if one does not already exist:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Create or update the local `.env` file:

```dotenv
OPENAI_API_KEY=your-valid-openai-api-key
OPENAI_MODEL=gpt-4o-mini
```

The application loads these values with `python-dotenv`. `.env` is ignored by Git;
never commit or log API credentials.

## Run the dashboard

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run frontend\dashboard.py
```

Use the **Live Incoming Ticket Feed** buttons to load a sample ticket, edit the
request if needed, and select **Analyze Maintenance Request**. The output shows
the extracted operational context, urgency indicators, missing-information
checklist, and validated JSON payload.

## Run tests

```powershell
.\.venv\Scripts\Activate.ps1
python -m pytest
```

## Day 01 boundary

The dashboard extracts and presents facts only. It does not include automated
dispatch, FastAPI, SQLite, SLA rules, graph scoring, multi-agent lease auditing,
or AIOps.
