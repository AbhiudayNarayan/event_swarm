# Progress

Update this at the end of each task, including anything left open.

## Stage 1: Rescue

Done on 1 January 2027 on the branch `stage-1-rescue`. All code is written and tested. Items marked **you**
need an account, a key or a person, so an agent cannot finish them.

- [x] S1-T01 · Make it start, and add a safety net
- [ ] S1-T02 · Replace GPT-4o before 14 January 2027. The code is done. **You:** run the comparison, set the
      variables on Render, deploy, and send one real chat message and one email
- [x] S1-T03 · Lock the door. **You:** change the Gmail app password
- [x] S1-T04 · Stop losing data
- [x] S1-T05 · Never act on the wrong session or the wrong people
- [x] S1-T06 · Fix the schedule
- [x] S1-T07 · Honest email sending
- [ ] S1-T08 · Q&A that knows the event. The code is done. **You:** the 18-of-20 score needs the real model. It
      is printed by the same comparison run
- [x] S1-T09 · Remove the fake posting
- [x] S1-T10 · Stop freezing, and send less to the model
- [x] S1-T11 · Finish the chat
- [ ] S1-T12 · Clean up. **You:** turn on secret scanning, and protect `main` in the GitHub settings
- [ ] Gate 1: do not start Stage 2 until all are true

### Run the model comparison before 14 January 2027

After that date the old model is gone and there is nothing to compare with. From `backend/`, with your key in
`backend/.env` and Docker running:

```
uv run python tests/golden/run.py --model gpt-4o --effort default --out tests/golden/before.json
uv run python tests/golden/run.py --out tests/golden/after.json
uv run python tests/golden/run.py --compare tests/golden/before.json tests/golden/after.json
```

Both runs use today's prompts, so a difference comes from the model and not from the prompt changes in T10.
This run also settles one open question: OpenAI's pages confirm that the new model accepts reasoning "none",
but do not say that it then accepts `temperature`. If every call fails with a message about temperature,
remove `temperature` in `llm.py`.

### Different from the plan

- The pack's `reference/` folder was not available, only the PDF. Stage 1 code was written from the task
  descriptions. Stage 2 needs `schema.sql`, `actions.py` and `campaign.py` from it.
- T05, T07, T08, T10 and T11 share commits, because they change the same function.
- All of Stage 1 is one branch with one commit per step, instead of one branch per task.
- `ADMIN_TOKEN` is always required, not only in production, so a forgotten `ENV` cannot open the API.
- Tests run with `python -m pytest`. Windows application control blocks the `pytest.exe` that uv creates.

### Found on the way and fixed

- Switching events kept the previous event's participants on the Email page, and saving put them on the new event.
- Renaming an event in Settings created a second event. Clearing a field did nothing. "Primary Social
  Platform" was never saved.
- `/api/swarm/run` opened any file path the caller named.
- Every email subject said "Neurathon '26", whatever the event was called.
- "Backend Connected" was always shown, even without a connection.

### Left open

- A delay or cancellation asked for in chat is saved at once, as in version 1. The Scheduler page asks first.
  Stage 3 turns both into proposals.
- `/api/swarm/run` and `/api/swarm/scenario` still have B26. No screen uses them. Fixed by S3-T05.
- `tools/csv_parser.py` is not used by anything and can be deleted.
- Old event documents may hold times such as "24:30". They are read as the next day.

## Stage 2: Platform

- [ ] S2-T01 · Create the new structure
- [ ] S2-T02 · Database and migrations
- [ ] S2-T03 · Keep organisations apart
- [ ] S2-T04 · Sign-in
- [ ] S2-T05 · Organisations, roles and invitations
- [ ] S2-T06 · Events, rooms, sessions and people
- [ ] S2-T07 · Approvals and the audit log
- [ ] S2-T08 · Background jobs that survive a crash
- [ ] S2-T09 · Files
- [ ] S2-T10 · Import people and schedules
- [ ] S2-T11 · Copy v1 data across
- [ ] S2-T12 · See what is happening
- [ ] Gate 2

## Stage 3: Agents

- [ ] S3-T01 · One place for models
- [ ] S3-T02 · See every step
- [ ] S3-T03 · Tests for AI quality
- [ ] S3-T04 · Tools
- [ ] S3-T05 · The planner
- [ ] S3-T06 · Scheduling with a solver
- [ ] S3-T07 · Communications
- [ ] S3-T08 · Content
- [ ] S3-T09 · Budget and logistics
- [ ] S3-T10 · Q&A with sources
- [ ] S3-T11 · Safety
- [ ] S3-T12 · Open it to other AI apps
- [ ] S3-T13 · Live progress
- [ ] S3-T14 · The watch officer
- [ ] Gate 3

## Stage 4: Product

- [ ] S4-T01 · Design system and app frame
- [ ] S4-T02 · Create an event
- [ ] S4-T03 · Schedule board, approvals and chat
- [ ] S4-T04 · Public event page and registration
- [ ] S4-T05 · Payments
- [ ] S4-T06 · QR tickets and check-in without internet
- [ ] S4-T07 · Email that arrives
- [ ] S4-T08 · WhatsApp
- [ ] S4-T09 · Social publishing
- [ ] S4-T10 · Hackathon: teams, projects, judging
- [ ] S4-T11 · Sponsors, vendors and spending
- [ ] S4-T12 · The event day
- [ ] S4-T13 · The attendee’s side
- [ ] S4-T14 · Retire v1
- [ ] Gate 4

## Stage 5: Launch

- [ ] S5-T01 · Production hosting as code
- [ ] S5-T02 · Safe releases
- [ ] S5-T03 · Secrets and keys
- [ ] S5-T04 · Know before users do
- [ ] S5-T05 · Load tests
- [ ] S5-T06 · Caching and limits
- [ ] S5-T07 · Backups and disaster
- [ ] S5-T08 · Security review
- [ ] S5-T09 · Privacy and India’s DPDP Act
- [ ] S5-T10 · Plans, billing and support
- [ ] S5-T11 · Drills and written steps
- [ ] S5-T12 · Go live in steps
- [ ] Gate 5: ready for customers
