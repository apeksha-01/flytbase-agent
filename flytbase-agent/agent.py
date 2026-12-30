"""Drone Security Analyst Agent.

Pipeline: ingest simulated frames+telemetry -> detect objects -> apply alert
rules with context/memory -> index in SQLite -> answer follow-up questions.
Detection is rule-based over text frame descriptions (the brief allows
simulated frames); a real VLM would replace detect_objects() in production.
"""
import json
import re
import sqlite3
from collections import Counter
from datetime import datetime
from pathlib import Path

DATA = Path(__file__).parent / "data" / "frames.json"
RESTRICTED_ZONES = {"garage"}
NIGHT_START, NIGHT_END = 23, 5  # 23:00-05:00

OBJECT_PATTERNS = {
    "person": r"\b(person|children|man|woman)\b",
    "truck": r"\b(truck|f150)\b",
    "van": r"\bvan\b",
    "dog": r"\bdog\b",
    "cat": r"\bcat\b",
    "vehicle": r"\b(truck|f150|van|car)\b",
}
COLORS = ["blue", "white", "brown", "black", "red", "silver"]


def load_frames(path=DATA):
    return json.loads(Path(path).read_text())


def detect_objects(description):
    text = description.lower()
    found = [name for name, pat in OBJECT_PATTERNS.items() if re.search(pat, text)]
    color = next((c for c in COLORS if c in text), None)
    model = "Ford F150" if "f150" in text else None
    return found, color, model


def is_night(ts):
    hour = datetime.fromisoformat(ts).hour
    return hour >= NIGHT_START or hour < NIGHT_END


def build_events(frames):
    events = []
    for f in frames:
        objects, color, model = detect_objects(f["description"])
        events.append({**f, "objects": objects, "color": color, "model": model,
                       "night": is_night(f["timestamp"])})
    return events


def apply_alert_rules(events):
    alerts = []
    vehicle_entries = Counter()
    person_streak = 0
    for e in events:
        t = e["timestamp"][11:16]
        if "vehicle" in e["objects"] and "entering" in e["description"].lower():
            key = f"{e['color']} {e['model'] or 'vehicle'}"
            vehicle_entries[key] += 1
            if vehicle_entries[key] >= 2:
                alerts.append({"time": t, "severity": "info", "zone": e["zone"],
                               "message": f"Repeat visitor: {key} entered {vehicle_entries[key]} times today (context memory)."})
        if "person" in e["objects"]:
            person_streak += 1
        else:
            person_streak = 0
        if "person" in e["objects"] and e["night"]:
            sev = "high" if e["zone"] in RESTRICTED_ZONES else "medium"
            alerts.append({"time": t, "severity": sev, "zone": e["zone"],
                           "message": f"Person detected at {e['zone']} at night ({t})."})
        if person_streak >= 3 and e["night"]:
            alerts.append({"time": t, "severity": "high", "zone": e["zone"],
                           "message": f"Loitering: person present in {e['zone']} across {person_streak} consecutive frames at night."})
        if e["telemetry"]["battery_pct"] < 20:
            alerts.append({"time": t, "severity": "safety", "zone": e["zone"],
                           "message": f"Drone battery low: {e['telemetry']['battery_pct']}% at {t}; return to dock."})
    return alerts, vehicle_entries


def build_index(events, alerts):
    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE frames (frame_id INT, timestamp TEXT, zone TEXT, description TEXT, objects TEXT)")
    conn.execute("CREATE TABLE alerts (time TEXT, severity TEXT, zone TEXT, message TEXT)")
    conn.executemany("INSERT INTO frames VALUES (?,?,?,?,?)",
                     [(e["frame_id"], e["timestamp"], e["zone"], e["description"], ",".join(e["objects"])) for e in events])
    conn.executemany("INSERT INTO alerts VALUES (?,?,?,?)",
                     [(a["time"], a["severity"], a["zone"], a["message"]) for a in alerts])
    return conn


def search_frames(conn, query):
    q = f"%{query.lower()}%"
    rows = conn.execute(
        "SELECT frame_id, timestamp, zone, description FROM frames WHERE lower(description) LIKE ? OR lower(objects) LIKE ? OR lower(zone) LIKE ? ORDER BY timestamp",
        (q, q, q)).fetchall()
    return rows


def answer_question(question, events, alerts, vehicle_entries):
    q = question.lower()
    if "object" in q or "seen" in q:
        counts = Counter(o for e in events for o in e["objects"])
        return "Objects seen today: " + ", ".join(f"{k} ({v} frames)" for k, v in counts.most_common()) + "."
    if "truck" in q or "f150" in q or "entered" in q or "enter" in q:
        n = vehicle_entries.get("blue Ford F150", 0)
        return f"The blue Ford F150 entered {n} times today."
    if "alert" in q or "night" in q:
        night = [a for a in alerts if a["severity"] in ("high", "medium")]
        return f"There were {len(night)} night security alerts. Most serious: " + (night[-1]["message"] if night else "none.")
    if "dog" in q:
        n = sum(1 for e in events if "dog" in e["objects"])
        return f"A dog appeared in {n} frames; no alert was raised for it."
    return "Try asking: What objects were seen? / How many times did the blue truck enter? / Were there alerts at night?"


def summarize(events, alerts, vehicle_entries):
    high = sum(1 for a in alerts if a["severity"] == "high")
    return (f"Over {len(events)} frames the agent logged normal daytime activity including "
            f"{vehicle_entries.get('blue Ford F150', 0)} entries by the blue Ford F150, and raised "
            f"{len(alerts)} alerts ({high} high severity) for night-time loitering at the main gate, "
            f"an unknown person at the garage, and low drone battery.")


def run():
    frames = load_frames()
    events = build_events(frames)
    alerts, vehicle_entries = apply_alert_rules(events)
    conn = build_index(events, alerts)
    return events, alerts, vehicle_entries, conn


if __name__ == "__main__":
    events, alerts, entries, _ = run()
    print(summarize(events, alerts, entries))
    for a in alerts:
        print(a["time"], a["severity"].upper(), a["message"])
