"""Streamlit interface for the Day 01 maintenance request analyser."""

import logging

import streamlit as st

from app.services.triage_analyzer import (
    TriageAnalyzerError,
    analyze_maintenance_request,
)

logging.basicConfig(level=logging.INFO)

st.set_page_config(page_title="RE-IQ Maintenance Analyser", page_icon="🏢")
st.title("RE-IQ Maintenance Request Analyser")
st.write("Extract structured details from a commercial property maintenance request.")

request_text = st.text_area(
    "Maintenance request",
    placeholder="Example: The west elevator in Harbor Tower is stuck between floors...",
    height=180,
)

if st.button("Analyze request", type="primary"):
    if not request_text.strip():
        st.warning("Enter a maintenance request before analyzing it.")
    else:
        with st.spinner("Analyzing the request..."):
            try:
                analysis = analyze_maintenance_request(request_text)
            except (TriageAnalyzerError, ValueError) as exc:
                st.error(str(exc))
            else:
                st.subheader("Analysis")
                st.json(analysis.model_dump(mode="json"))
