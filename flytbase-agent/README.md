# Drone Security Analyst Agent (FlytBase assignment prototype)

Streamlit dashboard over simulated drone frames + telemetry for one day at a
fixed property. Detects objects, applies alert rules with context memory
(repeat vehicles, loitering), indexes frames in SQLite, answers follow-up
questions, and generates a one-sentence summary.

Run: `pip install -r requirements.txt && streamlit run app.py`
Tests: `python test_agent.py`
