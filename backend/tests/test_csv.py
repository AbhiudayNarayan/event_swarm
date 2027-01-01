from pathlib import Path

import pytest

from tools.csv_safe import read_csv, write_csv

# Written by frontend/src/csv.js. frontend/src/csv.test.js checks that it still writes exactly this.
FROM_BROWSER = Path(__file__).parent / "data" / "people_from_browser.csv"

AWKWARD = [
    "Rao, Priya",
    "=1+1",
    "'=1+1",
    "-Ana",
    "+91 98765 43210",
    "@home",
    'Say "hi"',
    "Two\nlines",
    "आशा",
    "'quoted'",
    "",
]


@pytest.mark.parametrize("text", AWKWARD)
def test_every_value_survives_writing_and_reading(text):
    written = write_csv([["name", "other"], [text, "x"]])
    assert read_csv(written)[1] == [text, "x"]


def test_formulas_are_not_live_in_a_spreadsheet():
    for text in ("=1+1", "+1", "-1", "@SUM(A1)", "\t=1"):
        assert write_csv([[text]]).lstrip('"').startswith("'")
    assert write_csv([[-5, 12.5]]) == "-5,12.5\r\n", "real numbers stay numbers"


def test_people_sent_by_the_email_page_arrive_unchanged(client, ai):
    ai.reply = "Hi {name}"
    response = client.post(
        "/api/email",
        files={"file": ("participants.csv", FROM_BROWSER.read_bytes())},
        data={"template": "Hi {name}"},
    )
    assert [r["name"] for r in response.json()["recipients"]] == [
        "Rao, Priya",
        "=1+1",
        'Say "hi"',
        "आशा वर्मा",
    ]


def test_people_with_commas_and_formulas_import_into_an_event(client, database):
    text = write_csv([["name", "email"], ["Rao, Priya", "priya@example.com"], ["=1+1", "one@example.com"]])
    client.post("/api/setup/context", data={"event_name": "Csv", "participants_csv": text})
    people = database.events.find_one({"event_id": "csv"})["participants"]
    assert [p["name"] for p in people] == ["Rao, Priya", "=1+1"]


def test_budget_export(client, event, database):
    database.events.update_one(
        {"event_id": "demo_fest"},
        {"$push": {"budget.expenses": {"name": "=cmd, x", "amount": 50, "notes": "a,b"}}},
    )
    rows = read_csv(client.get("/api/budget/export").json()["csv"])
    assert rows[1] == ["Hall", "400", "Venue", "", "", ""]
    assert rows[2] == ["=cmd, x", "50", "", "", "", "a,b"]
