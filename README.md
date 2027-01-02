# EL Swarm

EL Swarm helps organisers run an event from one place: schedule, people, emails, social posts, budget,
logistics and attendee questions. You write what happened in plain words, for example "the keynote is 30
minutes late, tell everyone affected". AI works out what you mean, ordinary code checks and carries it out,
and you approve every email before it is sent.

It began at Neurathon 2026. This is version 1, now safe to demo. The plan for version 2 is in
[docs/plan](docs/plan).

## What it does today

| Screen | What you can do |
|---|---|
| Events | Create events from CSV, Excel-exported CSV, JSON or plain text, and switch between them |
| Event Settings | Dates, venue, branding and the base email text |
| Scheduler | See clashes (same room or speaker), add, edit, cancel, delete, and preview a delay before saving it |
| Swarm | Chat: delay or cancel a session, draft emails and posts, ask about budget and equipment |
| Email Agent | Draft one email per person, read each exact text, approve, and see what happened to each one |
| Content Agent | Draft posts for X, LinkedIn and Instagram, with a character count and a copy button |
| Budget, Logistics | Track spending, equipment and issues. Code does the sums; AI only comments on them |
| Q&A Bot | Answers from the saved schedule, and names the session each answer came from |

## What it does not do yet

- **It does not publish to social networks.** Posts are drafts that you copy.
- **There are no user accounts.** Everyone shares one password, and one event is active for everybody.
- **Email goes through one Gmail account,** which allows about 500 emails a day.
- The live activity feed works in one browser tab at a time.

## Run it on your computer

You need [uv](https://docs.astral.sh/uv/), [Node.js](https://nodejs.org/) 22 or newer, Docker, and an
[OpenAI API key](https://platform.openai.com/api-keys).

**1. Database**

```bash
docker run -d --name el-swarm-mongo -p 127.0.0.1:27017:27017 -v el-swarm-data:/data/db mongo:8
```

If port 27017 is taken, use `-p 127.0.0.1:27018:27017` and change the port in `MONGODB_URI` below.

**2. Settings.** Create `backend/.env`:

```bash
OPENAI_API_KEY=your_openai_key
MONGODB_URI=mongodb://localhost:27017
MONGODB_DB=event_swarm

# The password for the sign-in screen, at least 32 characters. Create one with:
#   python -c "import secrets; print(secrets.token_urlsafe(32))"
ADMIN_TOKEN=paste_your_random_password_here

# Shows the API documentation at /docs. Leave it out on a server.
ENV=development

# Only needed for sending email. Use a Gmail app password, not your normal password.
GMAIL_USER=
GMAIL_APP_PASSWORD=
```

**3. Backend**

```bash
cd backend
uv sync
uv run python -m uvicorn main:app --port 8000
```

**4. Website,** in a second terminal:

```bash
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173 and sign in with your `ADMIN_TOKEN`.

## Try it

1. **Events → Create New Event.** Upload `backend/sample_data/sample_participants.csv` and
   `sample_schedule.json`.
2. **Scheduler.** The sample has 3 real clashes. Edit a session, refresh, and see that it stayed.
3. **Scheduler → Live Tracking → Delay.** You see the new times first, then save them.
4. **Swarm:** "Send a reminder to all judges". Read the emails. Nothing is sent until you approve.
5. **Swarm:** "Cancel the workshop". There are three, so it asks which one.
6. **Q&A Bot:** "What time is the keynote?"

## Settings for a server

| Variable | Meaning |
|---|---|
| `ADMIN_TOKEN` | Required. The app does not start without at least 32 characters |
| `CORS_ORIGINS` | Website addresses that may call the API, separated by commas |
| `LLM_FAST` | The OpenAI model. The default is in `backend/llm.py` |
| `LLM_REASONING_EFFORT` | `none` by default. Use `default` for a model that does not know this setting |
| `AI_REQUESTS_PER_MINUTE` | 20 by default, for the whole app |

`render.yaml` and `netlify.toml` describe the Render and Netlify deployment.

## Checks

The tests start their own MongoDB in Docker, use a fake AI and a fake mail server, and never go online.

```bash
cd backend
uv run ruff check . && uv run ruff format --check . && uv run python -m pytest -q

cd frontend
npm run lint && npm test && npm run build
```

To compare two AI models on the same inputs, see `backend/tests/golden/run.py`. It uses the real OpenAI API.

## How it is built

- `backend/`: FastAPI, MongoDB, LangChain with OpenAI
  - `chat.py` turns a sentence into a checked plan; `selection.py` decides which session and which people
  - `schedule_api.py` and `tools/conflict_checker.py` hold all schedule changes and time arithmetic
  - `email_batches.py` and `mail.py` store, approve and send emails
  - `agents/` writes text; `llm.py` is the only file that names a model
- `frontend/`: React, Vite, Tailwind CSS
