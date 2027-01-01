"""Shared fixtures. Tests use a throwaway MongoDB container and a fake model, never the internet."""

import os
import shutil
import socket
import subprocess
import time
import uuid

import pymongo
import pytest

# Set before main.py is imported: load_dotenv() never overrides a variable that already exists,
# so a developer's real .env cannot leak into a test run.
TEST_TOKEN = "test-token-" + "x" * 32
os.environ.update(
    {
        "OPENAI_API_KEY": "test-key",
        "GMAIL_USER": "sender@example.com",
        "GMAIL_APP_PASSWORD": "not-a-real-password",
        "MONGODB_URI": "mongodb://127.0.0.1:1",
        "ADMIN_TOKEN": TEST_TOKEN,
        "ENV": "test",
        "CORS_ORIGINS": "http://localhost:5173",
        "LANGSMITH_TRACING": "false",
    }
)

LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1", None, ""}


@pytest.fixture(autouse=True)
def no_internet(monkeypatch):
    """Any attempt to look up an outside host fails the test."""
    real = socket.getaddrinfo

    def guarded(host, *args, **kwargs):
        name = host.decode() if isinstance(host, bytes) else host
        if name not in LOCAL_HOSTS:
            raise OSError(f"Tests must not reach the internet (tried {name})")
        return real(host, *args, **kwargs)

    monkeypatch.setattr(socket, "getaddrinfo", guarded)


@pytest.fixture(autouse=True)
def fresh_ai_limit():
    import security

    security._recent_ai_requests.clear()


@pytest.fixture(scope="session")
def mongo_uri():
    """Use TEST_MONGODB_URI when given (CI does this), otherwise start a container of our own."""
    given = os.getenv("TEST_MONGODB_URI")
    if given:
        yield given
        return
    if not shutil.which("docker"):
        pytest.exit("Tests need Docker, or TEST_MONGODB_URI pointing at an empty MongoDB.", returncode=2)
    run = ["docker", "run", "-d", "--rm", "--tmpfs", "/data/db", "-p", "127.0.0.1::27017", "mongo:8"]
    container = subprocess.run(run, check=True, capture_output=True, text=True).stdout.strip()
    try:
        port = subprocess.run(
            ["docker", "port", container, "27017/tcp"], check=True, capture_output=True, text=True
        ).stdout.split(":")[-1]
        uri = f"mongodb://127.0.0.1:{port.strip()}"
        deadline = time.monotonic() + 40
        while True:
            try:
                pymongo.MongoClient(uri, serverSelectionTimeoutMS=500).admin.command("ping")
                break
            except pymongo.errors.PyMongoError:
                if time.monotonic() > deadline:
                    raise
                time.sleep(0.2)
        yield uri
    finally:
        subprocess.run(["docker", "stop", "-t", "1", container], capture_output=True, check=False)


@pytest.fixture
def database(mongo_uri, monkeypatch):
    """A new, empty database for every test. Returns a synchronous handle for checking results."""
    import db

    name = f"test_{uuid.uuid4().hex[:12]}"
    monkeypatch.setenv("MONGODB_URI", mongo_uri)
    monkeypatch.setenv("MONGODB_DB", name)
    monkeypatch.setattr(db, "_client", None)
    monkeypatch.setattr(db, "_db", None)
    client = pymongo.MongoClient(mongo_uri)
    yield client[name]
    client.drop_database(name)
    client.close()


class FakeAI:
    """Stands in for the model. Set `reply` to text, or to a function of the messages."""

    def __init__(self):
        self.reply = "{}"
        self.calls = []

    def answer(self, prompt):
        from langchain_core.messages import AIMessage

        if isinstance(prompt, str):
            messages = [("human", prompt)]
        else:
            messages = [(m.type, m.content) for m in prompt]
        self.calls.append(messages)
        text = self.reply(messages) if callable(self.reply) else self.reply
        return AIMessage(content=text)


@pytest.fixture
def ai(monkeypatch):
    from langchain_openai import ChatOpenAI

    fake = FakeAI()

    async def ainvoke(self, prompt, *args, **kwargs):
        return fake.answer(prompt)

    monkeypatch.setattr(ChatOpenAI, "invoke", lambda self, prompt, *a, **k: fake.answer(prompt))
    monkeypatch.setattr(ChatOpenAI, "ainvoke", ainvoke)
    return fake


@pytest.fixture
def client(database, ai):
    from fastapi.testclient import TestClient

    import main

    with TestClient(main.app, headers={"Authorization": f"Bearer {TEST_TOKEN}"}) as test_client:
        yield test_client


SCHEDULE = [
    {"id": "E001", "name": "Opening Keynote", "speaker": "Dr. Maya Patel", "day": 1,
     "start_time": "09:00", "end_time": "10:00", "room": "Hall A", "status": "upcoming"},
    {"id": "E002", "name": "Workshop: Agents", "speaker": "Arjun Rao", "day": 1,
     "start_time": "10:00", "end_time": "11:00", "room": "Hall A", "status": "upcoming"},
    {"id": "E003", "name": "Workshop: Databases", "speaker": "Priya Nair", "day": 1,
     "start_time": "10:00", "end_time": "11:00", "room": "Room 101", "status": "upcoming"},
    {"id": "E004", "name": "Closing Ceremony", "speaker": "", "day": 2,
     "start_time": "17:00", "end_time": "18:00", "room": "Hall A", "status": "upcoming"},
]  # fmt: skip

PEOPLE = [
    {"name": "Asha Verma", "email": "asha@example.com", "role": "participant", "team_name": "Byte",
     "registered_events": ["E001"]},
    {"name": "Ben Okoro", "email": "ben@example.com", "role": "participant", "team_name": "Nova",
     "registered_events": ["E002"]},
    {"name": "Chen Li", "email": "chen@example.com", "role": "mentor", "team_name": "",
     "registered_events": ["E003"]},
]  # fmt: skip


@pytest.fixture
def event(database, client):
    """An active event with a schedule, people, a budget and some history."""
    import copy

    doc = {
        "event_id": "demo_fest",
        "event_name": "Demo Fest",
        "is_active": True,
        "dates": {"start": "2027-03-01", "end": "2027-03-02", "total_days": 2},
        "venue": "Main Campus",
        "city": "Silchar",
        "description": "A two day fest",
        "target_audience": "students",
        "email_template": "Hi {name}, welcome.",
        "key_speakers": "Dr. Maya Patel",
        "wifi_password": "secret-wifi",
        "branding": {"hashtags": ["#DemoFest"]},
        "organiser": {"name": "Demo Team", "email": "team@example.com"},
        "schedule": copy.deepcopy(SCHEDULE),
        "participants": copy.deepcopy(PEOPLE),
        "rooms": [{"room_id": "hall_a", "name": "Hall A", "capacity": 300}],
        "sponsors": [],
        "budget": {"total": 1000, "allocations": {"Venue": 1000},
                   "expenses": [{"expense_id": "x1", "name": "Hall", "amount": 400, "category": "Venue"}]},
        "outputs": {"generated_posts": [], "schedule_changes": [], "email_drafts": [],
                    "chat_history": [{"role": "user", "content": "hello", "timestamp": "2027-01-01"}]},
    }  # fmt: skip
    database.events.insert_one(doc)
    client.post("/api/events/demo_fest/activate")
    return doc


@pytest.fixture
def sessions(database):
    """Read the saved sessions as {id: session}."""
    return lambda: {s["id"]: s for s in database.events.find_one({"event_id": "demo_fest"})["schedule"]}


def chat_model_reply(plan, template="Hello {name}, news.\n{my_sessions}"):
    """A model that returns `plan` for the planning call and `template` for every drafting call."""
    import json

    def reply(messages):
        if "return a plan" in messages[0][1]:
            return json.dumps({"understood": "Understood.", **plan})
        if "social media posts" in messages[0][1]:
            return json.dumps({"twitter": "Post", "linkedin": "", "instagram": "", "announcement": ""})
        return template

    return reply


class FakeMailServer:
    """Stands in for smtplib.SMTP_SSL. `behaviour` maps an address to an error to raise."""

    def __init__(self):
        self.delivered = []
        self.behaviour = {}
        self.logins = 0
        self.login_error = None
        self.delay = 0

    def __call__(self, *args, **kwargs):
        return self

    def login(self, user, password):
        self.logins += 1
        if self.login_error:
            raise self.login_error

    def send_message(self, message):
        time.sleep(self.delay)
        error = self.behaviour.get(message["To"])
        if error:
            raise error
        self.delivered.append((message["To"], message["Subject"], message.get_content()))

    def rset(self):
        pass

    def quit(self):
        pass


@pytest.fixture
def mailbox(monkeypatch):
    import smtplib

    server = FakeMailServer()
    monkeypatch.setattr(smtplib, "SMTP_SSL", server)
    return server
