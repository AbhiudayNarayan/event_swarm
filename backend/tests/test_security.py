import io
import re
import zipfile

import pytest
from fastapi.testclient import TestClient
from starlette.routing import WebSocketRoute
from starlette.websockets import WebSocketDisconnect

import main
import security
from tests.conftest import TEST_TOKEN

PUBLIC = {"/", "/healthz"}


@pytest.fixture
def stranger(client):
    """The same running app, with no token."""
    return TestClient(main.app)


def all_routes(routes):
    """Included routers are nested, so look inside them too."""
    for route in routes:
        inner = getattr(route, "original_router", None)
        if inner is not None:
            yield from all_routes(inner.routes)
        else:
            yield route


def test_every_route_needs_the_token(stranger):
    checked = set()
    for route in all_routes(main.app.routes):
        if isinstance(route, WebSocketRoute) or "WebSocket" in type(route).__name__:
            continue
        path = re.sub(r"{[^}]+}", "x", route.path)
        checked.add(route.path)
        for method in route.methods - {"HEAD", "OPTIONS"}:
            status = stranger.request(method, path).status_code
            assert status == (200 if path in PUBLIC else 401), f"{method} {path} answered {status}"
    assert checked == set(main.app.openapi()["paths"]), "the walk above missed a route"
    assert "/api/events/{event_id}/sessions/{session_id}/delay/apply" in checked


@pytest.mark.parametrize(
    "header", ["", "Bearer", "Bearer wrong", f"Basic {TEST_TOKEN}", TEST_TOKEN, f"Bearer {TEST_TOKEN}x"]
)
def test_wrong_tokens_are_refused(stranger, header):
    assert stranger.get("/api/events", headers={"Authorization": header}).status_code == 401


@pytest.mark.parametrize("path", ["/docs", "/redoc", "/openapi.json", "/api//events", "/api/events/"])
def test_docs_and_odd_paths_are_closed(stranger, path):
    assert stranger.get(path).status_code == 401


@pytest.mark.parametrize("token", ["", "short", "   "])
def test_app_refuses_to_start_without_a_long_token(monkeypatch, token):
    monkeypatch.setenv("ADMIN_TOKEN", token)
    with pytest.raises(RuntimeError, match="ADMIN_TOKEN"), TestClient(main.app):
        pass


@pytest.mark.parametrize("first_message", ["wrong", "", None])
def test_websocket_closes_without_the_token(stranger, monkeypatch, first_message):
    monkeypatch.setattr(security, "WEBSOCKET_TOKEN_SECONDS", 0.2)
    with stranger.websocket_connect("/ws/swarm") as socket:
        if first_message is not None:
            socket.send_text(first_message)
        with pytest.raises(WebSocketDisconnect) as closed:
            socket.receive_text()
    assert closed.value.code == 4401


@pytest.mark.parametrize("leaves_during", ["accept", "receive_text", "close"])
def test_leaving_the_page_during_sign_in_is_not_an_error(leaves_during):
    import asyncio

    class Visitor:
        async def _step(self, name):
            if name == leaves_during:
                raise WebSocketDisconnect(code=1006)

        async def accept(self):
            await self._step("accept")

        async def receive_text(self):
            await self._step("receive_text")
            return "wrong"

        async def close(self, code, reason):
            await self._step("close")

    assert asyncio.run(security.accept_websocket(Visitor())) is False


def test_websocket_receives_activity_with_the_token(client, event, ai):
    ai.reply = '{"understood": "hi", "agents_firing": []}'
    with client.websocket_connect("/ws/swarm") as socket:
        socket.send_text(TEST_TOKEN)
        client.post("/api/swarm/chat", json={"message": "hello"})
        assert socket.receive_json()["agent"] == "orchestrator"


def test_cors_allows_only_listed_websites(client):
    def allowed(origin):
        response = client.options(
            "/api/events", headers={"Origin": origin, "Access-Control-Request-Method": "GET"}
        )
        return response.headers.get("access-control-allow-origin")

    assert allowed("http://localhost:5173") == "http://localhost:5173"
    assert allowed("https://evil.example.com") is None


def test_browser_can_read_a_401(stranger):
    response = stranger.get("/api/events", headers={"Origin": "http://localhost:5173"})
    assert response.status_code == 401
    assert response.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_a_star_in_the_settings_does_not_open_cors(monkeypatch):
    monkeypatch.setenv("CORS_ORIGINS", "*, https://app.example.com/")
    assert security.allowed_origins() == ["https://app.example.com"]


def test_ai_requests_are_limited(client, event, ai, monkeypatch):
    monkeypatch.setenv("AI_REQUESTS_PER_MINUTE", "2")
    ai.reply = '{"understood": "hi", "agents_firing": []}'
    answers = [client.post("/api/swarm/chat", json={"message": "hi"}) for _ in range(3)]
    assert [a.status_code for a in answers] == [200, 200, 429]
    assert int(answers[2].headers["retry-after"]) > 0


def upload(client, name, content):
    return client.post("/api/email", files={"file": (name, content)}, data={"template": "Hi {name}"})


def excel(rows):
    import openpyxl

    book = openpyxl.Workbook()
    for row in rows:
        book.active.append(row)
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def test_csv_and_excel_uploads_work(client, ai):
    ai.reply = "Hello {name}"
    for name, content in (
        ("people.csv", "Name,Email,role\nआशा वर्मा,asha@example.com,mentor\n".encode("utf-8-sig")),
        ("people.xlsx", excel([["Name", "Email", "role"], ["आशा वर्मा", "asha@example.com", "mentor"]])),
    ):
        response = upload(client, name, content)
        assert response.status_code == 200, response.text
        assert response.json()["recipients"][0]["body"] == "Hello आशा वर्मा"


def test_bad_uploads_are_refused(client):
    bomb = io.BytesIO()
    with zipfile.ZipFile(bomb, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("xl/workbook.xml", b"0" * (60 * 1024 * 1024))
    assert upload(client, "people.exe", b"name,email").status_code == 415
    assert upload(client, "people.csv", b"MZ\x00\x01program").status_code == 415
    assert upload(client, "people.xlsx", b"name,email\n").status_code == 415
    assert upload(client, "people.xlsx", bomb.getvalue()).status_code == 413
    assert upload(client, "people.csv", b"a" * (5 * 1024 * 1024 + 1)).status_code == 413


def test_caller_cannot_make_the_server_open_a_file(client, ai, tmp_path):
    secret = tmp_path / "people.csv"
    secret.write_text("name,email,role,team_name\nHidden Person,hidden@example.com,judge,X\n")
    clash = {"start_time": "09:00", "end_time": "10:00", "room": "A", "speaker": "S", "day": 1}
    ai.reply = '{"resolved_schedule": [], "changes_made": []}'
    response = client.post(
        "/api/swarm/run",
        json={"csv_path": str(secret), "events": [{"name": "One", **clash}, {"name": "Two", **clash}]},
    )
    assert "Hidden Person" not in response.text
