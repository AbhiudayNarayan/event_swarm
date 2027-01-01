import smtplib
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from tests.conftest import TEST_TOKEN

CSV = "name,email,role,team_name\n" + "".join(
    f"P{n},p{n}@example.com,participant,T{n}\n" for n in range(1, 6)
)
REFUSED = smtplib.SMTPRecipientsRefused({"p3@example.com": (550, b"No such user")})


def draft(client, csv=CSV, template="Hi {name} of {team_name}"):
    return client.post(
        "/api/email", files={"file": ("people.csv", csv.encode())}, data={"template": template}
    )


@pytest.fixture
def batch(client, event, ai, mailbox):
    ai.reply = lambda messages: messages[-1][1].split("Template:\n")[1]
    return draft(client).json()


def states(body):
    return {r["email"][:2]: r["state"] for r in body["recipients"]}


def call(client, batch, action, **body):
    return client.post(f"/api/email/batches/{batch['batch_id']}/{action}", json=body)


def test_nothing_is_sent_before_approval(batch, mailbox):
    assert batch["status"] == "draft"
    assert batch["counts"]["pending"] == 5
    assert batch["recipients"][0]["body"] == "Hi P1 of T1"
    assert batch["subject"] == "Update from Demo Fest"
    assert mailbox.logins == 0


def test_one_bad_address_does_not_stop_the_rest_and_retry_sends_one(client, batch, mailbox):
    mailbox.behaviour = {"p3@example.com": REFUSED}
    result = call(client, batch, "approve").json()
    assert result["counts"] == {"pending": 0, "attempting": 0, "sent": 4, "failed": 1, "unknown": 0}
    failed = next(r for r in result["recipients"] if r["state"] == "failed")
    assert failed["error"] == "The mail server refused it: 550 No such user"
    assert mailbox.logins == 1, "one login for the whole batch"

    mailbox.behaviour = {}
    assert call(client, batch, "retry").json()["counts"]["sent"] == 5
    assert sorted(to for to, _, _ in mailbox.delivered) == [f"p{n}@example.com" for n in range(1, 6)]
    call(client, batch, "retry")
    call(client, batch, "approve")
    assert len(mailbox.delivered) == 5


def test_approvals_at_the_same_moment_send_once(client, batch, mailbox):
    mailbox.delay = 0.02
    with ThreadPoolExecutor(10) as pool:
        list(pool.map(lambda _: call(client, batch, "approve"), range(10)))
    assert len(mailbox.delivered) == 5


def test_a_broken_connection_is_unknown_until_a_person_decides(client, batch, mailbox):
    mailbox.behaviour = {
        "p2@example.com": smtplib.SMTPServerDisconnected("gone"),
        "p4@example.com": TimeoutError(),
    }
    result = call(client, batch, "approve").json()
    assert states(result) == {"p1": "sent", "p2": "unknown", "p3": "sent", "p4": "unknown", "p5": "sent"}
    mailbox.behaviour = {}
    assert states(call(client, batch, "retry").json())["p2"] == "unknown", "never retried on its own"
    assert call(client, batch, "decide", email="p1@example.com", state="failed").status_code == 409
    call(client, batch, "decide", email="p2@example.com", state="sent")
    call(client, batch, "decide", email="p4@example.com", state="failed")
    assert states(call(client, batch, "retry").json())["p4"] == "sent"
    assert len(mailbox.delivered) == 4


def test_wrong_gmail_password_is_explained(client, batch, mailbox):
    mailbox.login_error = smtplib.SMTPAuthenticationError(535, b"bad")
    result = call(client, batch, "approve").json()
    assert result["counts"]["failed"] == 5
    assert "Gmail refused the login" in result["recipients"][0]["error"]
    assert mailbox.logins == 3, "it stops trying after three failures"
    mailbox.login_error = None
    assert call(client, batch, "retry").json()["counts"]["sent"] == 5


def test_missing_gmail_settings_change_nothing(client, batch, monkeypatch):
    monkeypatch.setenv("GMAIL_USER", "")
    assert call(client, batch, "approve").status_code == 503
    assert client.get(f"/api/email/batches/{batch['batch_id']}").json()["status"] == "draft"


def test_restart_in_the_middle_never_repeats_an_email(client, batch, mailbox, database, monkeypatch):
    database.email_batches.update_one(
        {"batch_id": batch["batch_id"]},
        {"$set": {"status": "sending", "recipients.0.state": "sent", "recipients.1.state": "attempting"}},
    )
    import db
    import main

    # A restarted app opens a new database connection.
    monkeypatch.setattr(db, "_client", None)
    monkeypatch.setattr(db, "_db", None)
    with TestClient(main.app, headers={"Authorization": f"Bearer {TEST_TOKEN}"}) as restarted:
        saved = restarted.get(f"/api/email/batches/{batch['batch_id']}").json()
        assert saved["status"] == "interrupted"
        assert states(saved)["p2"] == "unknown"
        result = call(restarted, batch, "retry").json()
    assert states(result) == {"p1": "sent", "p2": "unknown", "p3": "sent", "p4": "sent", "p5": "sent"}
    assert [to[:2] for to, _, _ in mailbox.delivered] == ["p3", "p4", "p5"]


def test_history_shows_what_was_sent_and_marks_old_drafts(client, batch, database):
    call(client, batch, "approve")
    database.events.update_one(
        {"event_id": "demo_fest"},
        {
            "$push": {
                "outputs.email_drafts": {"timestamp": "2026-01-01", "subject": "Old", "recipients": [{}]}
            }
        },
    )
    new, old = client.get("/api/outputs/email-drafts").json()["drafts"]
    assert new["counts"]["sent"] == 5
    assert new["recipients"][0]["at"].startswith("20")
    assert (old["status"], old["total"]) == ("not_recorded", 1)


def test_unknown_batch(client, event, mailbox):
    assert call(client, {"batch_id": "nope"}, "approve").status_code == 404


@pytest.mark.parametrize("template", ["Hi {nmae}", "Hi {name", "Hi {}", "Hi name}"])
def test_bad_placeholders_in_the_template_are_refused(client, event, ai, template):
    response = draft(client, template=template)
    assert response.status_code == 422
    assert ai.calls == []


def test_bad_ai_draft_falls_back_to_the_organisers_words(client, event, ai):
    ai.reply = "Dear {first_name}, hi"
    body = draft(client).json()
    assert body["recipients"][0]["body"] == "Hi P1 of T1"
    assert "your own wording" in body["notes"][0]


def test_names_with_braces_are_reported_not_mailed(client, event, ai):
    ai.reply = "Hi {name}"
    csv = "name,email\n{role},odd@example.com\nFine,fine@example.com\nNo Mail,\n"
    body = draft(client, csv=csv).json()
    assert [r["name"] for r in body["recipients"]] == ["Fine"]
    assert "odd@example.com" in body["notes"][0]
    assert "1 people have no valid email address" in body["notes"][1]


def test_line_breaks_in_an_address_cannot_add_headers():
    from mail import Mailer, NotSent

    with pytest.raises(NotSent):
        Mailer().send("a@example.com", "Hi\nBcc: victim@example.com", "x")
