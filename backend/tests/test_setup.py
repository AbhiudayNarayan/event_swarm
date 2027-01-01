import json

import pytest

SETTINGS = {
    "event_name": "Demo Fest 2027",
    "event_date": "2027-04-01",
    "venue": "Auditorium",
    "expected_footfall": "450",
    "target_audience": "developers",
    "description": "New text",
    "key_speakers": "Dr. A\nProf. B",
    "email_template": "Hello {name}",
    "organiser_name": "New Team",
    "hashtags": "#One #Two",
    "social_platform": "LinkedIn",
}


def save(client, **fields):
    return client.post("/api/setup/context", data=fields)


def test_every_settings_field_survives_save_and_reload(client, event):
    assert save(client, event_id="demo_fest", **SETTINGS).json()["status"] == "ok"
    active = client.get("/api/events/active").json()
    assert active["event_id"] == "demo_fest", "renaming must not create a second event"
    assert active["event_name"] == "Demo Fest 2027"
    assert active["dates"] == {"start": "2027-04-01", "end": "2027-03-02", "total_days": 2}
    assert active["venue"] == "Auditorium"
    assert active["expected_footfall"] == 450
    assert active["organiser"]["name"] == "New Team"
    assert active["branding"]["hashtags"] == ["#One", "#Two"]
    assert active["branding"]["primary_platform"] == "LinkedIn"
    for field in ("target_audience", "description", "key_speakers", "email_template"):
        assert active[field] == SETTINGS[field]


def test_a_cleared_field_is_saved_and_an_absent_one_is_untouched(client, event):
    save(client, event_id="demo_fest", description="")
    active = client.get("/api/events/active").json()
    assert active["description"] == ""
    assert active["venue"] == "Main Campus"
    assert len(active["schedule"]) == 4


def test_same_name_does_not_overwrite_the_first_event(client, event, database):
    clash = save(client, event_name="Demo Fest", venue="Elsewhere")
    assert clash.status_code == 409
    assert clash.json()["detail"]["code"] == "event_exists"
    assert database.events.count_documents({}) == 1

    second = save(client, event_name="Demo Fest", venue="Elsewhere", allow_duplicate_name="true").json()
    assert second["event_id"] == "demo_fest_2"
    assert database.events.find_one({"event_id": "demo_fest"})["venue"] == "Main Campus"
    assert [e["event_id"] for e in database.events.find({"is_active": True})] == ["demo_fest_2"]


@pytest.mark.parametrize("answer", ["not json", '{"a": 1}', "[]"])
def test_a_failed_read_keeps_the_old_schedule_and_says_so(client, event, ai, sessions, answer):
    before = sessions()
    ai.reply = answer
    body = save(client, event_id="demo_fest", schedule_natural="something odd").json()
    assert body["status"] == "partial"
    assert "schedule was not changed" in " ".join(body["warnings"])
    assert sessions() == before


@pytest.mark.parametrize(
    "fields", [{"event_name": ""}, {"venue": "x"}, {"event_id": "demo_fest", "event_name": " "}]
)
def test_an_event_needs_a_name(client, event, fields):
    assert save(client, **fields).status_code == 422


def test_unknown_event_and_bad_number_are_refused(client, event):
    assert save(client, event_id="nope", venue="x").status_code == 404
    assert save(client, event_id="demo_fest", expected_footfall="many").status_code == 422


def line_reader(skip=()):
    """A model that reads the lines it is asked for, except the ones in `skip`."""

    def reply(messages):
        out = []
        for line in messages[-1][1].splitlines()[1:]:
            number, text = line.split(": ", 1)
            if int(number) in skip:
                continue
            out.append(
                {"source_line": int(number), "heading": True}
                if text.startswith("Day")
                else {"source_line": int(number), "name": text, "day": 1}
            )
        return json.dumps(out)

    return reply


def test_120_line_schedule_is_complete_and_numbered(client, database, ai):
    ai.reply = line_reader()
    text = "Day 1\n" + "\n".join(f"Talk {n}" for n in range(120))
    body = save(client, event_name="Long", schedule_natural=text).json()
    assert body["status"] == "ok"
    saved = database.events.find_one({"event_id": "long"})["schedule"]
    assert [s["name"] for s in saved] == [f"Talk {n}" for n in range(120)]
    assert len({s["id"] for s in saved}) == 120
    assert all("source_line" not in s for s in saved)
    assert all("Day 1" in call[1][1] for call in ai.calls), "every part needs the headings before it"


def test_lines_that_were_not_read_are_named(client, ai):
    ai.reply = line_reader(skip={3})
    body = save(client, event_name="Gap", schedule_natural="Day 1\nTalk A\nTalk B\nTalk C").json()
    assert body["events_loaded"] == 2
    assert 'line 3 "Talk B"' in body["warnings"][0]


def test_repeated_session_ids_are_renumbered(client, database):
    sessions = [
        {"id": "E001", "name": "A"},
        {"id": "E001", "name": "B"},
        {"name": "C"},
        {"id": "E002", "name": "D"},
    ]
    body = save(client, event_name="Ids", schedule_json=json.dumps(sessions)).json()
    saved = database.events.find_one({"event_id": "ids"})["schedule"]
    assert [s["id"] for s in saved] == ["E001", "E003", "E004", "E002"]
    assert "repeated the ID E001" in body["warnings"][0]


def test_new_people_list_keeps_sign_ups(client, event, database):
    csv = "name,email,role\nAsha V,ASHA@example.com,mentor\nNew Person,new@example.com,judge\n"
    save(client, event_id="demo_fest", participants_csv=csv)
    people = {p["name"]: p for p in database.events.find_one({"event_id": "demo_fest"})["participants"]}
    assert people["Asha V"]["registered_events"] == ["E001"]
    assert people["Asha V"]["role"] == "mentor"
    assert people["Asha V"]["team_name"] == "Byte"
    assert people["New Person"]["registered_events"] == []


def test_broken_rows_in_a_people_file_are_named(client):
    csv = "name,email\nAsha,asha@example.com\nRao, Priya,priya@example.com\n,\nBen,ben@example.com\n"
    body = save(client, event_name="Rows", participants_csv=csv).json()
    assert body["participants_loaded"] == 2
    assert body["warnings"] == ["These rows could not be read: 3."]


def test_people_are_saved_to_the_event_they_belong_to(client, event, database):
    """Someone else activates another event while this page is still open on Demo Fest."""
    save(client, event_name="Other Event", participants_csv="name,email\nOther,other@example.com\n")
    people = [{"name": "Edited", "email": "edited@example.com"}]
    client.post("/api/participants/save", json={"event_id": "demo_fest", "participants": people})
    saved = {e["event_id"]: [p["name"] for p in e["participants"]] for e in database.events.find({})}
    assert saved == {"demo_fest": ["Edited"], "other_event": ["Other"]}
    assert client.post("/api/participants/save", json={"participants": people}).status_code == 422
