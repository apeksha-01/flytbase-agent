import pandas as pd
import streamlit as st

from agent import answer_question, run, search_frames, summarize

st.set_page_config(page_title="Drone Security Analyst Agent", layout="wide")
st.title("🚁 Drone Security Analyst Agent")
st.caption("Prototype over simulated drone frames + telemetry (one day at a fixed property).")

events, alerts, vehicle_entries, conn = run()

tab_overview, tab_log, tab_alerts, tab_search, tab_ask, tab_how = st.tabs(
    ["Overview", "Event Log", "Alerts", "Frame Search", "Ask the Agent", "How it works"])

with tab_overview:
    st.subheader("One-sentence summary")
    st.info(summarize(events, alerts, vehicle_entries))
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Frames indexed", len(events))
    c2.metric("Alerts", len(alerts))
    c3.metric("High severity", sum(1 for a in alerts if a["severity"] == "high"))
    c4.metric("Blue F150 entries", vehicle_entries.get("blue Ford F150", 0))
    st.subheader("Latest alerts")
    st.dataframe(pd.DataFrame(alerts), use_container_width=True)

with tab_log:
    st.dataframe(pd.DataFrame([{
        "time": e["timestamp"][11:16], "zone": e["zone"], "description": e["description"],
        "objects": ", ".join(e["objects"]), "battery %": e["telemetry"]["battery_pct"],
        "altitude m": e["telemetry"]["altitude_m"],
    } for e in events]), use_container_width=True)

with tab_alerts:
    for a in alerts:
        icon = {"high": "🔴", "medium": "🟠", "safety": "🟡", "info": "🔵"}[a["severity"]]
        st.write(f"{icon} **{a['time']} · {a['severity'].upper()} · {a['zone']}** — {a['message']}")

with tab_search:
    q = st.text_input("Search frames by object, zone or keyword", placeholder="e.g. truck, garage, person")
    if q:
        rows = search_frames(conn, q)
        st.write(f"{len(rows)} matching frame(s)")
        st.dataframe(pd.DataFrame(rows, columns=["frame", "timestamp", "zone", "description"]),
                     use_container_width=True)

with tab_ask:
    for preset in ["What objects were seen?", "How many times did the blue truck enter?",
                   "Were there alerts at night?"]:
        if st.button(preset):
            st.success(answer_question(preset, events, alerts, vehicle_entries))
    custom = st.text_input("Or ask your own question")
    if custom:
        st.success(answer_question(custom, events, alerts, vehicle_entries))

with tab_how:
    st.markdown("""
**Pipeline:** ingest frames+telemetry → detect objects → alert rules with context
memory (repeat vehicles, loitering streaks) → SQLite frame index → Q&A + summary.

**Alert rules:** person at night (23:00–05:00); person in a restricted zone
(garage) at night = high; same zone across 3+ consecutive night frames =
loitering; same vehicle entering 2+ times = repeat-visitor context; battery
< 20% = safety alert.

**Production path:** replace text descriptions with a VLM (e.g. CLIP/BLIP or a
vision LLM) for detection, stream telemetry via a queue, store frames in object
storage with a vector index for semantic search, and push alerts to the owner's phone.
""")
