# EL Swarm — Event Logistics Swarm 
This project was made during the Neurathon 2026 and I am currently improving it to reduce the bugs that were present in it during hackathon submission.

> A multi-agent AI platform for end-to-end event management.

EL Swarm orchestrates **7 specialized GPT‑4o agents** through a single LangGraph-powered workflow to automate coordination across scheduling, communications, budgeting, logistics, and attendee Q&A. Built for **Neurathon ’26**.

---

## ✨ Highlights

- **One prompt → full workflow**: trigger the swarm and watch each agent collaborate in sequence.
- **Real-time dashboard**: React + Tailwind UI with **WebSocket** activity streaming.
- **Conflict-aware scheduling**: detect & resolve schedule overlaps from JSON input.
- **Personalized outreach**: generate invite/follow-up emails from participant CSVs.
- **Social content in minutes**: draft platform-specific posts + a posting plan.
- **Budget & logistics tracking**: allocations, expenses, vendors, venue notes.
- **Grounded attendee Q&A**: answers based on the current schedule + generated artifacts.

## 🧠 Agents

| Agent | What it does |
|------|--------------|
| **Swarm Orchestrator** | Runs the end‑to‑end multi-agent graph |
| **Scheduler** | Detects conflicts + proposes resolutions |
| **Email** | Drafts personalized emails from participant data |
| **Content / Social** | Generates LinkedIn/Twitter/Instagram content + schedule |
| **Budget** | Tracks allocations, expenses, and summaries |
| **Logistics** | Manages vendors, venue, and operational notes |
| **Participant Q&A** | Answers attendee questions grounded in event context |

## 🧱 Tech Stack

- **Backend**: FastAPI, LangGraph, LangChain, OpenAI (GPT‑4o), Motor (MongoDB), WebSockets
- **Frontend**: React, Vite, Tailwind CSS
- **Data**: CSV/JSON sample inputs for quick demos

## 📁 Project Structure

- `backend/`
  - `main.py` — FastAPI app + HTTP/WebSocket endpoints
  - `orchestrator.py` — LangGraph `swarm_app` wiring nodes
  - `state.py` — `SwarmState` definition
  - `db.py` — MongoDB connection (Motor) + helpers
  - `agents/` — content, scheduler, email, budget, logistics, qa, registry
  - `tools/` — schedule conflict + CSV utilities
  - `sample_data/` — demo participants/schedule/sponsors
  - `requirements.txt` — backend dependencies
- `frontend/`
  - Vite + React + Tailwind dashboard
  - `src/pages/` — Dashboard, Swarm, Content, Scheduler, Budget, Email, Logistics, Q&A

---

## 🚀 Quickstart

### 1) Backend (FastAPI)

You need [uv](https://docs.astral.sh/uv/) and Docker.

```bash
docker run -d --name el-swarm-mongo -p 27017:27017 -v el-swarm-data:/data/db mongo:8
cd backend
uv sync
```

Create `backend/.env`:

```bash
OPENAI_API_KEY=your_openai_key
MONGODB_URI=mongodb://localhost:27017
MONGODB_DB=event_swarm
# The password for the sign-in screen, at least 32 characters. Create one with:
#   python -c "import secrets; print(secrets.token_urlsafe(32))"
ADMIN_TOKEN=paste_your_random_password_here
ENV=development
```

Run the API:

```bash
uv run python -m uvicorn main:app --reload --port 8000
```

Run the tests (they start their own MongoDB and never use the internet):

```bash
uv run python -m pytest -q
```

### 2) Frontend (React)

```bash
cd frontend
npm install
npm run dev
```

Open the printed dev URL (typically `http://localhost:5173`) and ensure the API base is `http://localhost:8000`.

---

## 🧪 Demo Flow

1. **Create/Select an Event** (Dashboard / Setup)
2. **Scheduler**: load `backend/sample_data/sample_schedule.json` to detect/resolve conflicts
3. **Content**: generate social posts + a posting schedule
4. **Email**: use `backend/sample_data/sample_participants.csv` for personalized outreach
5. **Budget**: set allocations + track expenses
6. **Logistics**: capture vendor/venue notes
7. **Swarm**: run the full orchestration and watch the live activity log
8. **Q&A**: ask attendee questions ("What time is the keynote?") grounded in your schedule
