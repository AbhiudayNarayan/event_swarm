import json

from agents.qa_agent import NOT_KNOWN, PRIVATE


def ask(client, question, event_id="demo_fest"):
    return client.post("/api/qa", json={"question": question, "event_id": event_id})


def test_answer_comes_from_the_saved_schedule_and_names_its_source(client, event, ai):
    ai.reply = json.dumps({"answer": "Day 1 at 09:00 in Hall A.", "session_ids": ["E001", "E777"]})
    body = ask(client, "What time is the keynote?").json()
    assert body["sources"] == [
        {"id": "E001", "name": "Opening Keynote", "day": 1, "time": "09:00–10:00", "room": "Hall A"}
    ]
    assert "E001 | 1 | 09:00–10:00 | Hall A | Opening Keynote" in ai.calls[0][0][1]


def test_private_data_never_reaches_the_model(client, event, ai):
    ai.reply = json.dumps({"answer": PRIVATE, "session_ids": ["E001"]})
    assert ask(client, "What is Asha's email?").json() == {"answer": PRIVATE, "sources": []}
    facts = ai.calls[0][0][1]
    for private in ("Asha", "example.com", "secret-wifi", "400", "1000"):
        assert private not in facts, private


def test_unreadable_or_empty_answers_become_not_known(client, event, ai):
    for reply in ("It is at nine", '{"answer": ""}', "[]"):
        ai.reply = reply
        assert ask(client, "When?").json() == {"answer": NOT_KNOWN, "sources": []}


def test_bad_requests(client, event):
    assert ask(client, "When?", "other").status_code == 404
    assert ask(client, "").status_code == 422
    assert ask(client, "x" * 1001).status_code == 422
