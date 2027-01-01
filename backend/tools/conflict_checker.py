"""Session times, clashes and delays. All arithmetic on times happens here, never in a model."""

import re
from typing import Any

DAY = 24 * 60
NOT_A_SPEAKER = {"", "n/a", "na", "none", "null", "tbd", "tba", "unknown", "-", "—"}
CLOCK = re.compile(r"^(\d{1,2}):(\d{2})(?::\d{2})?\s*([ap]m)?$", re.IGNORECASE)

Session = dict[str, Any]


class UnreadableSession(ValueError):
    """The day or times of a session make no sense. The message says why."""


def parse_clock(value: Any) -> int:
    """Minutes after midnight. Hours 24 to 47 mean the next day: older versions saved "24:30"."""
    match = CLOCK.match(str(value or "").strip())
    if not match:
        raise UnreadableSession(f'the time "{value or ""}" is not like 09:30')
    hour, minute, half = int(match[1]), int(match[2]), (match[3] or "").lower()
    if half:
        if not 1 <= hour <= 12:
            raise UnreadableSession(f'the time "{value}" is not like 09:30')
        hour = hour % 12 + (12 if half == "pm" else 0)
    if hour > 47 or minute > 59:
        raise UnreadableSession(f'the time "{value}" is not like 09:30')
    return hour * 60 + minute


def format_clock(minutes: int) -> str:
    return f"{minutes % DAY // 60:02d}:{minutes % 60:02d}"


def session_day(session: Session) -> int:
    given = session.get("day")
    if given in (None, ""):
        return 1
    match = re.search(r"\d+", str(given))
    if not match or int(match[0]) < 1:
        raise UnreadableSession(f'the day "{given}" is not a number')
    return int(match[0])


def span(session: Session) -> tuple[int, int]:
    """Start and end in minutes from the start of day 1. An end before the start is the next day."""
    start, end = parse_clock(session.get("start_time")), parse_clock(session.get("end_time"))
    if start == end:
        raise UnreadableSession("it ends at the time it starts")
    if end < start:
        end += DAY
    offset = (session_day(session) - 1) * DAY
    return offset + start, offset + end


def at(session: Session, start: int, end: int) -> Session:
    """A copy of the session at new times, moved to the next day where needed."""
    return {
        **session,
        "day": start // DAY + 1,
        "start_time": format_clock(start),
        "end_time": format_clock(end),
    }


def is_cancelled(session: Session) -> bool:
    return str(session.get("status", "")).strip().lower() == "cancelled"


def _key(value: Any) -> str:
    return " ".join(str(value or "").split()).casefold()


def _shared(a: Session, b: Session) -> list[str]:
    """What two sessions both need: the room, the speaker, or both."""
    shared = []
    if _key(a.get("room")) and _key(a.get("room")) == _key(b.get("room")):
        shared.append("room")
    if _key(a.get("speaker")) not in NOT_A_SPEAKER and _key(a.get("speaker")) == _key(b.get("speaker")):
        shared.append("speaker")
    return shared


def _readable(sessions: list[Session]) -> tuple[list[tuple[Session, int, int]], list[dict]]:
    timed, unreadable = [], []
    for session in sessions:
        if is_cancelled(session):
            continue
        try:
            timed.append((session, *span(session)))
        except UnreadableSession as problem:
            unreadable.append(
                {"id": session.get("id"), "name": session.get("name") or "(no name)", "reason": str(problem)}
            )
    return timed, unreadable


def find_conflicts(sessions: list[Session]) -> tuple[list[dict], list[dict]]:
    """Return (conflicts, sessions that could not be checked)."""
    timed, unreadable = _readable(sessions)
    conflicts = []
    for i, (a, start_a, end_a) in enumerate(timed):
        for b, start_b, end_b in timed[i + 1 :]:
            if start_a >= end_b or start_b >= end_a:
                continue
            first, last = max(start_a, start_b), min(end_a, end_b)
            for kind in _shared(a, b):
                overlap = f"{format_clock(first)}–{format_clock(last)}"
                conflicts.append(
                    {
                        "type": kind,
                        "id1": a.get("id"),
                        "id2": b.get("id"),
                        "event1": a.get("name"),
                        "event2": b.get("name"),
                        kind: a.get(kind),
                        "day": first // DAY + 1,
                        "time_overlap": overlap,
                        "conflict_detail": (
                            f"Day {first // DAY + 1}, {overlap}: '{a.get('name')}' and '{b.get('name')}' "
                            f"both need {a.get(kind)}."
                        ),
                    }
                )
    return conflicts, unreadable


def check_conflicts(sessions: list[Session]) -> list[dict]:
    return find_conflicts(sessions)[0]


def _change(before: Session, after: Session, reason: str) -> dict:
    times = ("day", "start_time", "end_time")
    return {
        "id": before.get("id"),
        "name": before.get("name"),
        "room": before.get("room"),
        "reason": reason,
        "before": {key: before.get(key) for key in times},
        "after": {key: after[key] for key in times},
    }


def _replace(sessions: list[Session], moved: dict[int, Session]) -> list[Session]:
    return [moved.get(id(session), session) for session in sessions]


def plan_overrun(sessions: list[Session], target: Session, minutes: int) -> tuple[list[Session], list[dict]]:
    """The target ends later. Push back only what would now clash with it, one after another.

    Returns (new schedule, changes). Nothing is changed in place.
    """
    target_start, target_end = span(target)
    placed = [(target, target_end, target_end + minutes)]
    moved = {id(target): at(target, target_start, target_end + minutes)}
    changes = [_change(target, moved[id(target)], "overran")]
    timed, _ = _readable(sessions)
    for session, start, end in sorted(timed, key=lambda item: item[1]):
        if session is target or start < target_start:
            continue
        push, reason = 0, ""
        for other, old_end, new_end in placed:
            # Pairs that already clashed before the delay are left for the organiser to sort out.
            if old_end <= start < new_end and new_end - start > push and _shared(other, session):
                push, reason = new_end - start, _shared(other, session)[0]
        placed.append((session, end, end + push))
        if push:
            moved[id(session)] = at(session, start + push, end + push)
            changes.append(_change(session, moved[id(session)], reason))
    return _replace(sessions, moved), changes


def plan_late_start(
    sessions: list[Session], target: Session, minutes: int
) -> tuple[list[Session], list[dict]]:
    """The target starts later. Every later session in its room that day moves by the same amount."""
    target_start, target_end = span(target)
    moved = {id(target): at(target, target_start + minutes, target_end + minutes)}
    changes = [_change(target, moved[id(target)], "late")]
    timed, _ = _readable(sessions)
    for session, start, end in sorted(timed, key=lambda item: item[1]):
        same_day = session_day(session) == session_day(target)
        if (
            session is target
            or start < target_start
            or not same_day
            or "room" not in _shared(session, target)
        ):
            continue
        moved[id(session)] = at(session, start + minutes, end + minutes)
        changes.append(_change(session, moved[id(session)], "room"))
    return _replace(sessions, moved), changes


def describe_change(change: dict) -> str:
    before, after = change["before"], change["after"]
    day = f" (day {after['day']})" if str(after["day"]) != str(before["day"] or 1) else ""
    return (
        f"{change['name']}: {before['start_time']}–{before['end_time']} is now "
        f"{after['start_time']}–{after['end_time']}{day}"
    )
