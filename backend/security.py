"""One shared password for the whole API until Stage 2 adds real accounts."""

import asyncio
import os
import secrets
import time
from collections import deque

from fastapi import HTTPException, WebSocket, WebSocketDisconnect
from starlette.responses import JSONResponse

PUBLIC_PATHS = {"/", "/healthz"}
DOCS_PATHS = {"/docs", "/openapi.json"}
MIN_TOKEN_LENGTH = 32
WEBSOCKET_TOKEN_SECONDS = 5


def is_development() -> bool:
    """Anything that does not say it is development is treated as production."""
    return os.getenv("ENV", "").strip().lower() == "development"


def check_settings() -> None:
    if len(os.getenv("ADMIN_TOKEN", "").strip()) < MIN_TOKEN_LENGTH:
        raise RuntimeError(
            f"ADMIN_TOKEN must be set to at least {MIN_TOKEN_LENGTH} random characters. Create one with: "
            'python -c "import secrets; print(secrets.token_urlsafe(32))"'
        )


def allowed_origins() -> list[str]:
    given = os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
    return [origin.strip().rstrip("/") for origin in given.split(",") if origin.strip() not in ("", "*")]


def token_is_valid(given: str) -> bool:
    expected = os.getenv("ADMIN_TOKEN", "").strip()
    return bool(expected) and secrets.compare_digest(given.encode(), expected.encode())


class RequireToken:
    """Refuse every HTTP request without the token, so a route added later is covered by default."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or self._is_public(scope["path"]):
            return await self.app(scope, receive, send)
        header = dict(scope["headers"]).get(b"authorization", b"").decode("latin-1")
        scheme, _, token = header.partition(" ")
        if scheme.lower() == "bearer" and token_is_valid(token.strip()):
            return await self.app(scope, receive, send)
        response = JSONResponse(
            {"detail": "Sign in first."}, status_code=401, headers={"WWW-Authenticate": "Bearer"}
        )
        await response(scope, receive, send)

    @staticmethod
    def _is_public(path: str) -> bool:
        return path in PUBLIC_PATHS or (is_development() and path in DOCS_PATHS)


async def accept_websocket(websocket: WebSocket) -> bool:
    """The token is the first message. In the address it would end up in logs."""
    try:
        await websocket.accept()
        try:
            first = await asyncio.wait_for(websocket.receive_text(), WEBSOCKET_TOKEN_SECONDS)
        except (TimeoutError, KeyError):
            first = ""
        if token_is_valid(first.strip()):
            return True
        await websocket.close(code=4401, reason="Sign in first.")
    except WebSocketDisconnect:
        # The visitor left the page before the sign-in was finished. That is normal.
        return False
    return False


_recent_ai_requests: deque[float] = deque()


async def ai_limit() -> None:
    """Dependency for routes that call the model: at most 20 a minute for the whole app."""
    limit = int(os.getenv("AI_REQUESTS_PER_MINUTE", "20"))
    now = time.monotonic()
    while _recent_ai_requests and now - _recent_ai_requests[0] > 60:
        _recent_ai_requests.popleft()
    if len(_recent_ai_requests) >= limit:
        wait = max(1, int(60 - (now - _recent_ai_requests[0])) + 1)
        raise HTTPException(
            429, f"Too many AI requests. Try again in {wait} seconds.", headers={"Retry-After": str(wait)}
        )
    _recent_ai_requests.append(now)
