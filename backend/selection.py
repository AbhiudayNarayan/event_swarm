"""Decide which session and which people a request means. When it is not clear, ask; never guess."""

from agents.email_agent import is_valid_email
from tools.conflict_checker import is_cancelled

ROLES = ("participant", "mentor", "judge", "speaker", "volunteer")
EVERYONE = {"everyone", "all"}


class NeedsAnswer(Exception):
    """Nothing was done. The message tells the organiser what is missing."""


def _key(value) -> str:
    return " ".join(str(value or "").split()).casefold()


def _where(session: dict) -> str:
    return (
        f"{session.get('name')} (day {session.get('day') or 1}, {session.get('start_time') or 'no time'}, "
        f"{session.get('room') or 'no room'})"
    )


def find_session(schedule: list[dict], session_id: str = "", name: str = "") -> dict:
    """An exact ID wins, then an exact name, then a part of a name that fits only one session."""
    wanted_id, wanted = str(session_id or "").strip(), _key(name)
    by_id = [s for s in schedule if wanted_id and str(s.get("id", "")) == wanted_id]
    if len(by_id) == 1:
        return by_id[0]
    if not wanted:
        raise NeedsAnswer(
            f"I could not find a session with the ID {wanted_id}. Which session do you mean?"
            if wanted_id
            else "Which session do you mean?"
        )
    active = [s for s in schedule if not is_cancelled(s)]
    for pool in (active, schedule):
        exact = [s for s in pool if _key(s.get("name")) == wanted]
        found = exact or [s for s in pool if wanted in _key(s.get("name"))]
        if len(found) == 1:
            return found[0]
        if found:
            options = "; ".join(_where(s) for s in found[:6])
            more = f"; and {len(found) - 6} more" if len(found) > 6 else ""
            raise NeedsAnswer(f"I found {len(found)} sessions called “{name}”: {options}{more}. Which one?")
    raise NeedsAnswer(f"I could not find a session called “{name}”. Which session do you mean?")


def is_linked(person: dict, session: dict) -> bool:
    """Signed up for the session, assigned to it, or speaking in it."""
    assigned = {_key(email) for email in session.get("assigned_emails") or []}
    return (
        _key(person.get("email")) in assigned
        or session.get("id") in (person.get("registered_events") or [])
        or bool(_key(session.get("speaker")))
        and _key(person.get("name")) == _key(session.get("speaker"))
    )


def resolve_audience(people: list[dict], role: str = "", session: dict | None = None) -> list[dict]:
    """The people who should get a message. An empty result is an error, never "everyone"."""
    wanted = _key(role)
    if wanted not in EVERYONE and wanted not in ROLES and wanted.endswith("s"):
        wanted = wanted[:-1]
    if not wanted and session is None:
        raise NeedsAnswer("Who should get this email? Name a role, a session, or say “everyone”.")
    if wanted and wanted not in EVERYONE and wanted not in ROLES:
        raise NeedsAnswer(f"I do not know the role “{role}”. Use one of: {', '.join(ROLES)}, or everyone.")

    chosen, seen = [], set()
    for person in people:
        email = _key(person.get("email"))
        if not is_valid_email(email) or email in seen:
            continue
        if wanted and wanted not in EVERYONE and _key(person.get("role") or "participant") != wanted:
            continue
        if session is not None and not is_linked(person, session):
            continue
        seen.add(email)
        chosen.append(person)
    if chosen:
        return chosen
    who = f"{wanted}s" if wanted and wanted not in EVERYONE else "people"
    if session is not None:
        raise NeedsAnswer(f"No {who} with an email address are linked to “{session.get('name')}”.")
    raise NeedsAnswer(f"No {who} with an email address are registered.")
