import pytest

from selection import NeedsAnswer, find_session, resolve_audience
from tests.conftest import PEOPLE, SCHEDULE


def test_exact_id_wins_even_with_a_blank_or_different_name():
    assert find_session(SCHEDULE, "E002", "")["id"] == "E002"
    assert find_session(SCHEDULE, "E002", "Opening Keynote")["id"] == "E002"


def test_names_match_without_capitals_and_by_a_unique_part():
    assert find_session(SCHEDULE, "", "opening  KEYNOTE")["id"] == "E001"
    assert find_session(SCHEDULE, "", "databases")["id"] == "E003"
    assert find_session(SCHEDULE, "E999", "keynote")["id"] == "E001"


def test_an_exact_name_beats_a_longer_one():
    schedule = [{"id": "a", "name": "Workshop"}, {"id": "b", "name": "Workshop: Agents"}]
    assert find_session(schedule, "", "workshop")["id"] == "a"


@pytest.mark.parametrize(
    ("session_id", "name", "message"),
    [
        ("", "", "Which session do you mean"),
        ("", "   ", "Which session do you mean"),
        ("E999", "", "ID E999"),
        ("", "Hackathon", "could not find a session called “Hackathon”"),
        ("", "workshop", "I found 2 sessions called “workshop”: Workshop: Agents (day 1, 10:00, Hall A)"),
    ],
)
def test_unclear_sessions_lead_to_a_question(session_id, name, message):
    with pytest.raises(NeedsAnswer) as question:
        find_session(SCHEDULE, session_id, name)
    assert message in str(question.value)


def test_a_cancelled_session_does_not_make_a_name_ambiguous():
    schedule = [{**SCHEDULE[1], "status": "cancelled"}, SCHEDULE[2]]
    assert find_session(schedule, "", "workshop")["id"] == "E003"


def names(*args):
    return [p["name"] for p in resolve_audience(PEOPLE, *args)]


def test_audiences():
    assert names("mentor") == ["Chen Li"]
    assert names("Mentors") == ["Chen Li"]
    assert names("everyone") == names("all") == ["Asha Verma", "Ben Okoro", "Chen Li"]
    assert names("", SCHEDULE[0]) == ["Asha Verma"]
    assert names("everyone", SCHEDULE[1]) == ["Ben Okoro"], "a session narrows, it never widens"


def test_speakers_and_assigned_people_count_as_linked():
    speaker = {"name": "dr. maya patel", "email": "maya@example.com", "role": "speaker"}
    assigned = {"name": "Dee", "email": "Dee@Example.com", "role": "volunteer"}
    session = {**SCHEDULE[0], "assigned_emails": ["dee@example.com"]}
    assert len(resolve_audience([speaker, assigned], "", session)) == 2
    with pytest.raises(NeedsAnswer):
        resolve_audience(
            [{"name": "", "email": "x@example.com"}], "", {"id": "Z", "name": "Z", "speaker": ""}
        )


@pytest.mark.parametrize(
    ("role", "session", "message"),
    [
        ("judge", None, "No judges with an email address are registered"),
        ("", None, "Who should get this email"),
        ("sponsor", None, "I do not know the role “sponsor”"),
        ("", SCHEDULE[3], "No people with an email address are linked to “Closing Ceremony”"),
        ("mentor", SCHEDULE[0], "No mentors with an email address are linked"),
    ],
)
def test_an_empty_audience_is_never_everyone(role, session, message):
    with pytest.raises(NeedsAnswer) as problem:
        resolve_audience(PEOPLE, role, session)
    assert message in str(problem.value)


def test_each_address_gets_one_email_and_bad_addresses_none():
    people = [
        {"name": "A", "email": "a@example.com"},
        {"name": "A again", "email": " A@example.com "},
        {"name": "B", "email": "nowhere"},
        {"name": "C", "email": "c@example.com, d@example.com"},
    ]
    assert [p["name"] for p in resolve_audience(people, "everyone")] == ["A"]
