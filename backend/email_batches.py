"""Emails waiting for approval, and what really happened to each one.

A batch is stored before anyone sees it. Approval names the batch, so the text cannot change on the way.
Each person moves through: pending -> attempting -> sent, failed or unknown. "attempting" is saved before
the mail server is called: if the app dies in between, the email may have gone out, so it is never retried
without a person deciding.
"""

import asyncio
import logging
import uuid
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from db import get_db
from mail import Mailer, MaybeSent, NoConnection, NotSent, is_configured

log = logging.getLogger(__name__)
router = APIRouter(prefix="/api/email/batches/{batch_id}")

WAIT_SECONDS = 20
GIVE_UP_AFTER = 3
_running: set[asyncio.Task] = set()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


async def create(event_id: str | None, trigger: str, result: dict[str, Any]) -> dict | None:
    """Store drafts as a new batch. Returns None when there is nobody to write to."""
    if not result["drafts"]:
        return None
    batch = {
        "batch_id": uuid.uuid4().hex,
        "event_id": event_id,
        "trigger": trigger,
        "timestamp": _now(),
        "status": "draft",
        "notes": [*result["problems"], *result["warnings"]],
        "recipients": [
            {**draft, "state": "pending", "error": None, "at": None} for draft in result["drafts"]
        ],
    }
    await get_db().email_batches.insert_one(batch)
    return view(batch)


def view(batch: dict) -> dict:
    """What the browser sees. Counts come from the saved states."""
    people = batch["recipients"]
    counts = Counter(person["state"] for person in people)
    return {
        "batch_id": batch["batch_id"],
        "trigger": batch["trigger"],
        "timestamp": batch["timestamp"],
        "status": batch["status"],
        "subject": people[0]["subject"],
        "notes": batch.get("notes", []),
        "total": len(people),
        "counts": {s: counts[s] for s in ("pending", "attempting", "sent", "failed", "unknown")},
        "first_names": [person["name"] for person in people[:5]],
        "recipients": people,
    }


async def load(batch_id: str) -> dict:
    batch = await get_db().email_batches.find_one({"batch_id": batch_id})
    if not batch:
        raise HTTPException(404, "These drafts no longer exist.")
    return batch


async def history(event_id: str, limit: int = 50) -> list[dict]:
    cursor = get_db().email_batches.find({"event_id": event_id}).sort("timestamp", -1).limit(limit)
    return [view(batch) async for batch in cursor]


async def mark_interrupted() -> None:
    """At start-up: anything still "attempting" was cut off, so its result is unknown."""
    await get_db().email_batches.update_many(
        {"status": "sending"},
        {
            "$set": {
                "status": "interrupted",
                "recipients.$[cut].state": "unknown",
                "recipients.$[cut].error": "The app stopped while sending this one.",
            }
        },
        array_filters=[{"cut.state": "attempting"}],
    )


async def _set_state(batch_id: str, email: str, allowed: list[str], state: str, error: str | None) -> bool:
    result = await get_db().email_batches.update_one(
        {"batch_id": batch_id, "recipients": {"$elemMatch": {"email": email, "state": {"$in": allowed}}}},
        {"$set": {"recipients.$.state": state, "recipients.$.error": error, "recipients.$.at": _now()}},
    )
    return result.modified_count == 1


async def _send_all(batch_id: str, states: list[str]) -> None:
    batch = await load(batch_id)
    mailer = Mailer()
    unreachable = 0
    try:
        for person in batch["recipients"]:
            if person["state"] not in states:
                continue
            email = person["email"]
            if not await _set_state(batch_id, email, states, "attempting", None):
                continue
            state, problem = "sent", None
            if unreachable >= GIVE_UP_AFTER:
                state, problem = "failed", "Not tried, because the mail server could not be reached."
            else:
                try:
                    await asyncio.to_thread(mailer.send, email, person["subject"], person["body"])
                    unreachable = 0
                except NoConnection as error:
                    unreachable += 1
                    state, problem = "failed", str(error)
                except NotSent as error:
                    state, problem = "failed", str(error)
                except MaybeSent as error:
                    state, problem = "unknown", str(error)
                except Exception as error:
                    log.exception("Unexpected problem while sending batch %s", batch_id)
                    state, problem = "unknown", f"Unexpected problem ({type(error).__name__})."
            await _set_state(batch_id, email, ["attempting", "unknown"], state, problem)
        await get_db().email_batches.update_one({"batch_id": batch_id}, {"$set": {"status": "done"}})
    finally:
        await asyncio.to_thread(mailer.close)


async def _start(batch_id: str, from_status: list[str], states: list[str]) -> bool:
    """Only the request that changes the status may send, so a double click sends once."""
    claimed = await get_db().email_batches.find_one_and_update(
        {"batch_id": batch_id, "status": {"$in": from_status}}, {"$set": {"status": "sending"}}
    )
    if not claimed:
        return False
    task = asyncio.create_task(_send_all(batch_id, states))
    _running.add(task)
    task.add_done_callback(_running.discard)
    # A large batch goes on after this answer. The page then asks for its progress.
    await asyncio.wait({task}, timeout=WAIT_SECONDS)
    return True


def _require_mail() -> None:
    if not is_configured():
        raise HTTPException(503, "Email is not set up: GMAIL_USER and GMAIL_APP_PASSWORD are missing.")


@router.get("")
async def get_batch(batch_id: str):
    return view(await load(batch_id))


@router.post("/approve")
async def approve(batch_id: str):
    _require_mail()
    await load(batch_id)
    await _start(batch_id, ["draft"], ["pending"])
    return view(await load(batch_id))


@router.post("/retry")
async def retry(batch_id: str):
    """Send again to the ones that failed, and after a crash also to those never tried."""
    _require_mail()
    batch = await load(batch_id)
    states = ["failed", "pending"] if batch["status"] == "interrupted" else ["failed"]
    await _start(batch_id, ["done", "interrupted"], states)
    return view(await load(batch_id))


class Decision(BaseModel):
    email: str
    state: Literal["sent", "failed"]


@router.post("/decide")
async def decide(batch_id: str, payload: Decision):
    """A person says what happened to an "unknown" email. "failed" allows sending it again."""
    await load(batch_id)
    note = (
        "An organiser confirmed it arrived."
        if payload.state == "sent"
        else "An organiser said it did not arrive."
    )
    if not await _set_state(batch_id, payload.email, ["unknown"], payload.state, note):
        raise HTTPException(409, "This email is not waiting for a decision.")
    return view(await load(batch_id))
