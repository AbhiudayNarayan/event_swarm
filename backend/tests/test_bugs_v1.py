"""One test for each Stage 1 bug, written before the fix.

strict=True turns a test red as soon as its bug is fixed, as a reminder to remove the mark.
"""

import json
from pathlib import Path

import pytest

SAMPLE = Path(__file__).parent.parent / "sample_data" / "sample_schedule.json"


def plan(**parts):
    """A decision in the shape the chat model returns."""
    return json.dumps({"understood": "ok", "agents_firing": [], "needs_approval": False, **parts})


@pytest.mark.xfail(strict=True, reason="B03")
def test_b03_saving_settings_keeps_budget_expenses_and_history(client, event, database):
    response = client.post(
        "/api/setup/context", data={"event_name": "Demo Fest", "event_id": "demo_fest", "venue": "New Hall"}
    )
    assert response.status_code == 200
    saved = database.events.find_one({"event_id": "demo_fest"})
    assert saved["venue"] == "New Hall"
    assert saved["budget"] == event["budget"]
    assert saved["outputs"]["chat_history"] == event["outputs"]["chat_history"]


@pytest.mark.xfail(strict=True, reason="B05")
def test_b05_upload_name_cannot_reach_another_file(client, tmp_path, monkeypatch):
    import main

    uploads = tmp_path / "uploads"
    uploads.mkdir()
    victim = tmp_path / "victim.csv"
    victim.write_text("original")
    monkeypatch.setattr(main, "UPLOAD_DIR", uploads, raising=False)
    client.post(
        "/api/email",
        files={"file": ("../victim.csv", b"name,email\nAsha,asha@example.com\n", "text/csv")},
        data={"template": "Hi {name}"},
    )
    assert victim.exists()
    assert victim.read_text() == "original"


@pytest.mark.xfail(strict=True, reason="B06")
def test_b06_blank_session_name_changes_nothing(client, event, ai, sessions):
    ai.reply = plan(
        agents_firing=["scheduler_agent"],
        scheduler_payload={"action": "mark_cancelled", "event_id": "", "event_name": ""},
    )
    client.post("/api/swarm/chat", json={"message": "cancel it"})
    assert [s["status"] for s in sessions().values()] == ["upcoming"] * 4


@pytest.mark.xfail(strict=True, reason="B07")
def test_b07_empty_role_does_not_become_everyone(client, event, ai):
    ai.reply = lambda messages: (
        plan(
            agents_firing=["email_agent"],
            email_payload={"filter_role": "judge", "body_instruction": "Be early"},
        )
        if "Orchestrator" in messages[0][1]
        else "Hello {name}"
    )
    body = client.post("/api/swarm/chat", json={"message": "email the judges"}).json()
    assert body["email_drafts"] == []


@pytest.mark.xfail(strict=True, reason="B09")
def test_b09_sample_schedule_has_three_conflicts():
    from tools.conflict_checker import check_conflicts

    assert len(check_conflicts(json.loads(SAMPLE.read_text(encoding="utf-8")))) == 3


@pytest.mark.xfail(strict=True, reason="B15")
def test_b15_reported_delay_changes_the_schedule(client, event, sessions, ai):
    ai.reply = "Move things along."
    client.post(
        "/api/schedule/delay",
        json={
            "delayed_event_id": "E001",
            "delayed_event_name": "Opening Keynote",
            "delay_minutes": 30,
            "all_events": event["schedule"],
        },
    )
    assert sessions()["E001"]["end_time"] == "10:30"


@pytest.mark.xfail(strict=True, reason="B22")
def test_b22_settings_page_gets_every_field_back(client, event):
    active = client.get("/api/events/active").json()
    for field in ("description", "target_audience", "email_template", "key_speakers"):
        assert active[field] == event[field]


@pytest.mark.xfail(strict=True, reason="B22")
def test_b22_chat_knows_the_event_dates(client, event, ai):
    ai.reply = plan()
    client.post("/api/swarm/chat", json={"message": "hello"})
    assert "TBD to TBD" not in ai.calls[0][0][1]


@pytest.mark.xfail(strict=True, reason="B23")
def test_b23_long_schedule_is_read_to_the_end(client, database, ai):
    lines = [f"Session number {n:03d} in Room {n % 9} on day 1 at a time to be decided" for n in range(120)]

    def parse(messages):
        seen = [line for line in messages[-1][1].splitlines() if "Session number" in line]
        return json.dumps([{"name": line.split(" in Room")[0].split("Session")[-1].strip()} for line in seen])

    ai.reply = parse
    client.post("/api/setup/context", data={"event_name": "Long", "schedule_natural": "\n".join(lines)})
    saved = database.events.find_one({"event_name": "Long"})["schedule"]
    assert len(saved) == 120
    assert saved[-1]["name"] == "number 119"
