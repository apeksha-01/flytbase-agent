from agent import answer_question, run, search_frames

events, alerts, entries, conn = run()


def test_truck_logged():
    assert any("truck" in e["objects"] for e in events)


def test_midnight_person_alert():
    assert any(a["zone"] == "main_gate" and a["severity"] in ("medium", "high") for a in alerts)


def test_loitering_alert():
    assert any("Loitering" in a["message"] for a in alerts)


def test_repeat_blue_vehicle_count():
    assert entries["blue Ford F150"] == 2


def test_garage_high_alert():
    assert any(a["zone"] == "garage" and a["severity"] == "high" for a in alerts)


def test_query_by_object():
    assert len(search_frames(conn, "truck")) >= 2


def test_query_by_zone():
    assert len(search_frames(conn, "garage")) == 3


def test_low_battery_alert():
    assert any(a["severity"] == "safety" for a in alerts)


def test_noon_delivery_no_alert():
    assert not any(a["time"].startswith("10:") for a in alerts)


def test_qa_truck_entries():
    assert "2 times" in answer_question("How many times did the blue truck enter?", events, alerts, entries)


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_")]
    for t in tests:
        t()
        print("PASS", t.__name__)
    print(f"{len(tests)}/{len(tests)} tests passed")
