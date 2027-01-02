import copy
import json
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from tests.conftest import SCHEDULE
from tools.conflict_checker import (
    UnreadableSession,
    find_conflicts,
    parse_clock,
    plan_late_start,
    plan_overrun,
    span,
)

SAMPLE = json.loads(
    (Path(__file__).parent.parent / "sample_data" / "sample_schedule.json").read_text(encoding="utf-8")
)
URL = "/api/events/demo_fest"


def session(id, start, end, room="Hall A", speaker="", day=1, **extra):
    return {"id": id, "name": id, "room": room, "speaker": speaker, "day": day,
            "start_time": start, "end_time": end, **extra}  # fmt: skip


def times(schedule):
    return {s["id"]: (s["day"], s["start_time"], s["end_time"]) for s in schedule}


def test_sample_schedule_has_exactly_the_three_real_conflicts():
    conflicts, unreadable = find_conflicts(SAMPLE)
    assert [(c["id1"], c["id2"], c["type"]) for c in conflicts] == [
        ("E002", "E003", "room"),
        ("E008", "E009", "speaker"),
        ("E014", "E015", "speaker"),
    ]
    assert unreadable == []


def test_conflicts_across_midnight_and_not_between_days():
    late = session("late", "23:00", "00:30")
    assert (
        find_conflicts([late, session("early", "00:00", "01:00", day=2)])[0][0]["time_overlap"]
        == "00:00–00:30"
    )
    assert find_conflicts([late, session("same day", "00:00", "01:00", day=1)])[0] == []
    assert find_conflicts([session("a", "09:00", "10:00"), session("b", "10:00", "11:00")])[0] == []


def test_room_names_match_loosely_and_missing_speakers_do_not_clash():
    a, b = session("a", "09:00", "10:00", room="Hall A"), session("b", "09:30", "10:30", room=" hall  a ")
    assert [c["type"] for c in find_conflicts([a, b])[0]] == ["room"]
    a, b = session("a", "09:00", "10:00", "X", "N/A"), session("b", "09:00", "10:00", "Y", "N/A")
    assert find_conflicts([a, b])[0] == []


def test_cancelled_sessions_do_not_clash():
    a, b = session("a", "09:00", "10:00"), session("b", "09:00", "10:00", status="cancelled")
    assert find_conflicts([a, b]) == ([], [])


def test_unreadable_sessions_are_named():
    rows = [
        session("ok", "09:00", "10:00"),
        session("bad", "soon", "10:00"),
        session("zero", "09:00", "09:00"),
    ]
    assert [(u["id"], u["reason"]) for u in find_conflicts(rows)[1]] == [
        ("bad", 'the time "soon" is not like 09:30'),
        ("zero", "it ends at the time it starts"),
    ]


@pytest.mark.parametrize(
    ("text", "minutes"), [("9:05", 545), ("09:05:00", 545), ("12:00 am", 0), ("1:30PM", 810), ("24:30", 1470)]
)
def test_clock_formats(text, minutes):
    assert parse_clock(text) == minutes


@pytest.mark.parametrize("text", ["", None, "9", "25:61", "13:00 pm", "48:00", "nine"])
def test_bad_clocks(text):
    with pytest.raises(UnreadableSession):
        parse_clock(text)


def test_overrun_pushes_only_what_would_clash():
    day = [
        session("a", "09:00", "10:00", "Hall A", "Ann"),
        session("b", "10:00", "11:00", "Hall A", "Bob"),
        session("c", "11:15", "12:00", "Hall A", "Cat"),
        session("d", "10:15", "11:00", "Room 1", "Ann"),
        session("e", "10:00", "11:00", "Room 2", "Eve"),
    ]
    before = copy.deepcopy(day)
    after, changes = plan_overrun(day, day[0], 30)
    assert times(after) == {
        "a": (1, "09:00", "10:30"),
        "b": (1, "10:30", "11:30"),
        "c": (1, "11:30", "12:15"),
        "d": (1, "10:30", "11:15"),
        "e": (1, "10:00", "11:00"),
    }
    assert [(c["id"], c["reason"]) for c in changes] == [
        ("a", "overran"), ("b", "room"), ("d", "speaker"), ("c", "room"),
    ]  # fmt: skip
    assert day == before, "the input must not change"


def test_delays_across_midnight_never_show_24_30():
    day = [
        session("a", "22:30", "23:45"),
        session("b", "23:45", "00:15"),
        session("c", "09:00", "10:00", day=2),
    ]
    after, _ = plan_overrun(day, day[0], 45)
    assert times(after) == {
        "a": (1, "22:30", "00:30"),
        "b": (2, "00:30", "01:00"),
        "c": (2, "09:00", "10:00"),
    }
    after, _ = plan_late_start(day, day[0], 45)
    assert times(after) == {
        "a": (1, "23:15", "00:30"),
        "b": (2, "00:30", "01:00"),
        "c": (2, "09:00", "10:00"),
    }


def test_cancelled_sessions_are_not_moved():
    day = [session("a", "09:00", "10:00"), session("b", "10:00", "11:00", status="cancelled")]
    assert len(plan_overrun(day, day[0], 30)[1]) == 1
    assert len(plan_late_start(day, day[0], 30)[1]) == 1


def test_overrun_never_creates_a_clash_in_500_random_schedules():
    rng = random.Random(7)
    for _ in range(500):
        day = []
        for n in range(12):
            start = rng.randrange(8 * 60, 23 * 60, 15)
            end = start + rng.choice([30, 45, 60, 90])
            new = session(str(n), f"{start // 60:02d}:{start % 60:02d}", f"{end // 60 % 24:02d}:{end % 60:02d}",
                          rng.choice("AB"), rng.choice(["", "Ann", "Bob", "Cat"]), rng.choice([1, 2]))  # fmt: skip
            if not find_conflicts([*day, new])[0]:
                day.append(new)
        target = rng.choice(day)
        after, changes = plan_overrun(day, target, rng.choice([5, 30, 120]))
        assert find_conflicts(after)[0] == []
        lengths = {s["id"]: span(s)[1] - span(s)[0] for s in day}
        assert all(span(s)[1] - span(s)[0] == lengths[s["id"]] for s in after if s["id"] != target["id"])
        assert len(changes) == sum(
            a != b for a, b in zip(times(after).items(), times(day).items(), strict=True)
        )


NEW = {"name": " Panel ", "room": "Room 9", "day": 2, "start_time": "9:00", "end_time": "10:00"}


def test_add_edit_cancel_delete_are_saved_with_history(client, event, sessions, database):
    added = client.post(f"{URL}/sessions", json=NEW).json()["schedule"][-1]
    assert (added["id"], added["name"], added["start_time"]) == ("E005", "Panel", "09:00")
    client.put(f"{URL}/sessions/E002", json={**NEW, "name": "Renamed", "speaker": "Arjun Rao"})
    client.post(f"{URL}/sessions/E003/cancel")
    client.delete(f"{URL}/sessions/E004")
    saved = sessions()
    assert set(saved) == {"E001", "E002", "E003", "E005"}
    assert saved["E002"]["name"] == "Renamed"
    assert saved["E003"]["status"] == "cancelled"
    history = client.get("/api/outputs/schedule-changes").json()["changes"]
    assert len(history) == 4
    assert client.get("/api/events/active").json()["events_count"] == 4


@pytest.mark.parametrize(
    "bad",
    [
        {"name": "  "},
        {"room": ""},
        {"start_time": "late"},
        {"end_time": "24:30"},
        {"day": 0},
        {"end_time": "09:00"},
    ],
)
def test_bad_sessions_are_refused(client, event, sessions, bad):
    assert client.post(f"{URL}/sessions", json={**NEW, **bad}).status_code == 422
    assert client.put(f"{URL}/sessions/E001", json={**NEW, **bad}).status_code == 422
    assert list(sessions()) == ["E001", "E002", "E003", "E004"]


def test_unknown_event_or_session_is_refused(client, event, sessions):
    assert client.delete(f"{URL}/sessions/E999").status_code == 404
    assert client.delete("/api/events/other/sessions/E001").status_code == 404
    assert len(sessions()) == 4


def test_people_editing_at_the_same_time_lose_nothing(client, event, sessions):
    with ThreadPoolExecutor(8) as pool:
        answers = list(
            pool.map(lambda n: client.post(f"{URL}/sessions", json={**NEW, "name": f"P{n}"}), range(8))
        )
    saved = [s["name"] for s in sessions().values() if s["name"].startswith("P")]
    accepted = [a for a in answers if a.status_code == 200]
    assert {a.status_code for a in answers} <= {200, 409}
    assert len(saved) == len(accepted) >= 1


def test_delay_preview_then_apply(client, event, sessions, ai):
    ai.reply = "The workshop starts later."
    preview = client.post(f"{URL}/sessions/E001/delay", json={"minutes": 30}).json()
    assert [c["id"] for c in preview["changes"]] == ["E001", "E002"]
    assert preview["summary"][1] == "Workshop: Agents: 10:00–11:00 is now 10:30–11:30"
    assert times(sessions().values()) == times(SCHEDULE)
    done = client.post(
        f"{URL}/sessions/E001/delay/apply", json={"minutes": 30, "version": preview["version"]}
    )
    assert done.status_code == 200
    assert sessions()["E002"]["start_time"] == "10:30"
    again = client.post(
        f"{URL}/sessions/E001/delay/apply", json={"minutes": 30, "version": preview["version"]}
    )
    assert again.status_code == 409, "a double click must not delay twice"
    assert sessions()["E002"]["start_time"] == "10:30"


def test_delay_works_when_the_ai_is_down(client, event, ai):
    def broken(messages):
        raise ConnectionError("no model")

    ai.reply = broken
    preview = client.post(f"{URL}/sessions/E001/delay", json={"minutes": 30}).json()
    assert len(preview["changes"]) == 2
    assert preview["advice"] == ""
    assert "AI service" in preview["advice_error"]


@pytest.mark.parametrize("minutes", [0, -5, 721])
def test_silly_delays_are_refused(client, event, minutes):
    assert client.post(f"{URL}/sessions/E001/delay", json={"minutes": minutes}).status_code == 422


def test_conflicts_endpoint_names_unreadable_sessions(client, event, database):
    database.events.update_one({"event_id": "demo_fest"}, {"$set": {"schedule.0.start_time": "morning"}})
    body = client.get(f"{URL}/conflicts").json()
    assert body["unreadable"][0]["id"] == "E001"
