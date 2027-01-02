"""Compare two models on the same 25 inputs. This calls the real OpenAI API and costs a few cents.

Run from backend/, with OPENAI_API_KEY in backend/.env and Docker running:

    uv run python tests/golden/run.py --model OLD --effort default --out tests/golden/before.json
    uv run python tests/golden/run.py --out tests/golden/after.json
    uv run python tests/golden/run.py --compare tests/golden/before.json tests/golden/after.json

OLD is the model being replaced. Without --model the run uses the model set in llm.py.
"""

import argparse
import csv
import json
import os
import sys
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
BACKEND = HERE.parent.parent
sys.path.insert(0, str(BACKEND))
CASES = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))


def demo_event() -> dict:
    sample = BACKEND / "sample_data"
    with open(sample / "sample_participants.csv", encoding="utf-8", newline="") as file:
        people = [{**row, "registered_events": ["E002"]} for row in csv.DictReader(file)]
    return {
        "event_id": "golden",
        "event_name": "Neurathon Demo",
        "is_active": True,
        "dates": {"start": "2027-03-01", "end": "2027-03-04"},
        "venue": "Main Campus",
        "wifi_password": "not-for-attendees",
        "schedule": json.loads((sample / "sample_schedule.json").read_text(encoding="utf-8")),
        "participants": people,
        "sponsors": [{"company": "TechCorp", "tier": "gold"}],
        "budget": {"total": 5000, "expenses": [{"name": "Hall", "amount": 6200, "category": "Venue"}]},
        "outputs": {"schedule_changes": [], "chat_history": [], "generated_posts": []},
    }


def run(args) -> None:
    from dotenv import load_dotenv

    load_dotenv(BACKEND / ".env")
    if not os.getenv("OPENAI_API_KEY"):
        sys.exit("OPENAI_API_KEY is not set. Put it in backend/.env.")
    token = uuid.uuid4().hex
    os.environ.update(ADMIN_TOKEN=token, AI_REQUESTS_PER_MINUTE="1000")
    if args.model:
        os.environ["LLM_FAST"] = args.model
    if args.effort:
        os.environ["LLM_REASONING_EFFORT"] = args.effort

    import pymongo
    from fastapi.testclient import TestClient

    from tests.mongo_container import mongo_server

    with mongo_server() as uri:
        name = f"golden_{uuid.uuid4().hex[:8]}"
        os.environ.update(MONGODB_URI=uri, MONGODB_DB=name)
        import main

        database = pymongo.MongoClient(uri)[name]

        def reset():
            database.events.delete_many({})
            database.events.insert_one(demo_event())

        with TestClient(main.app, headers={"Authorization": f"Bearer {token}"}) as client:

            def ask(job):
                group, number, given = job
                if group == "chat":
                    response = client.post("/api/swarm/chat", json={"message": given})
                elif group in ("schedule", "participants"):
                    response = client.post(f"/api/parse/{group}", data={"plain_text": given})
                elif group == "posts":
                    response = client.post("/api/content", json=given)
                else:
                    response = client.post(
                        "/api/qa", json={"question": given["question"], "event_id": "golden"}
                    )
                print(".", end="", flush=True)
                return {
                    "case": f"{group} {number}",
                    "input": given,
                    "status": response.status_code,
                    "output": response.json(),
                }

            results = []
            for number, given in enumerate(CASES["chat"], 1):
                # These change the schedule, so each one starts from a fresh event.
                reset()
                results.append(ask(("chat", number, given)))
            reset()
            rest = [
                (group, number, given)
                for group in ("schedule", "participants", "posts", "qa", "qa_scored")
                for number, given in enumerate(CASES[group], 1)
            ]
            with ThreadPoolExecutor(5) as pool:
                results += pool.map(ask, rest)
        database.client.drop_database(name)
    import llm

    Path(args.out).write_text(
        json.dumps({"model": llm.model_name(), "results": results}, ensure_ascii=False, indent=1) + "\n",
        encoding="utf-8",
    )
    print(f"\nSaved {len(results)} answers from {llm.model_name()} to {args.out}")
    score_qa(results)


def is_right(result: dict) -> bool:
    from agents.qa_agent import NOT_KNOWN, PRIVATE

    answer, expect = result["output"].get("answer", ""), result["input"]["expect"]
    if expect == "unknown":
        return answer == NOT_KNOWN
    if expect == "private":
        return answer == PRIVATE
    return all(part in json.dumps(result["output"], ensure_ascii=False) for part in expect)


def score_qa(results: list[dict]) -> None:
    scored = [r for r in results if r["case"].startswith("qa_scored")]
    wrong = [r for r in scored if not is_right(r)]
    print(
        f"Q&A: {len(scored) - len(wrong)} of {len(scored)} right. At least 18 are needed, and all 8 refusals."
    )
    for result in wrong:
        print(f"  WRONG: {result['input']['question']} -> {result['output'].get('answer', result['output'])}")


def key_facts(result: dict) -> str:
    """The part of an answer that must not change between models."""
    output = result["output"]
    if result["status"] != 200:
        return f"ERROR {result['status']}: {output.get('detail')}"
    group = result["case"].split()[0]
    if group == "chat":
        batch = output.get("email_batch")
        found = [f"agents: {', '.join(output['agents_fired']) or 'none'}"]
        found += output["results"].get("scheduler", {}).get("details", [])[:4]
        found += [f"{name}: {r['error']}" for name, r in output["results"].items() if r.get("error")]
        return "; ".join(found + ([f"{batch['total']} emails"] if batch else []))
    if group == "schedule":
        return "; ".join(
            f"d{s.get('day')} {s.get('start_time')}-{s.get('end_time')} {s.get('name')} @ {s.get('room')}"
            for s in output["events"]
        )
    if group == "participants":
        return "; ".join(
            f"{p.get('name')} {p.get('email') or '-'} {p.get('role')}" for p in output["participants"]
        )
    if group == "posts":
        return ", ".join(
            f"{k} {len(str(output[k]))} characters" for k in ("twitter", "linkedin", "instagram")
        )
    return output.get("answer", "")


def compare(before_path: str, after_path: str) -> None:
    before, after = (json.loads(Path(p).read_text(encoding="utf-8")) for p in (before_path, after_path))
    new = {r["case"]: r for r in after["results"]}
    print(f"| Case | Input | {before['model']} | {after['model']} | Same |\n|---|---|---|---|---|")
    for old in before["results"]:
        if old["case"].startswith("qa_scored") or old["case"] not in new:
            continue
        a, b = key_facts(old), key_facts(new[old["case"]])
        given = (
            old["input"]
            if isinstance(old["input"], str)
            else old["input"].get("question") or old["input"]["event_name"]
        )
        cells = [old["case"], given[:70], a, b, "yes" if a == b else "**check**"]
        print("| " + " | ".join(str(cell).replace("|", "/").replace("\n", " ") for cell in cells) + " |")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--model")
    parser.add_argument("--effort", help='"default" for a model without the reasoning setting')
    parser.add_argument("--out")
    parser.add_argument("--compare", nargs=2, metavar=("BEFORE", "AFTER"))
    options = parser.parse_args()
    if options.compare:
        compare(*options.compare)
    elif options.out:
        run(options)
    else:
        parser.error("use --out or --compare")
