"""The web application: the phone client's files and its WebSocket."""

import asyncio

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from starlette.types import ASGIApp, Receive, Scope, Send

from memo.api.auth import DeviceStore
from memo.api.session import Session
from memo.config import ROOT
from memo.core.audit import AuditLog
from memo.llm.client import LLMClient
from memo.network import is_local_client
from memo.tools.base import Tool
from memo.tools.memory import Memory

AUTH_SECONDS = 10


class LocalOnly:
    """Refuse anything that does not come from the home network."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] in ("http", "websocket"):
            client = scope.get("client")
            if not client or not is_local_client(client[0]):
                if scope["type"] == "websocket":
                    await send({"type": "websocket.close", "code": 1008})
                else:
                    await send({"type": "http.response.start", "status": 403, "headers": []})
                    await send({"type": "http.response.body", "body": b"Home network only."})
                return
        await self._app(scope, receive, send)


def create_app(
    store: DeviceStore,
    llm: LLMClient,
    tools: dict[str, Tool],
    audit: AuditLog,
    memory: Memory | None = None,
) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(LocalOnly)

    @app.websocket("/ws")
    async def connect(socket: WebSocket) -> None:
        await socket.accept()
        # The token comes in the first message so it never appears in URLs or logs.
        try:
            message = await asyncio.wait_for(socket.receive_json(), AUTH_SECONDS)
            token = str(message["token"])
        except WebSocketDisconnect:
            return
        except (TimeoutError, ValueError, KeyError, TypeError):
            await socket.close(code=4401)
            return
        device = store.verify(token)
        if device is None:
            await socket.close(code=4401)
            return
        store.mark_connected(device)
        await socket.send_json({"type": "ready"})
        await Session(socket, token, store, llm, tools, audit, memory).run()

    client = ROOT / "client"
    if client.is_dir():
        app.mount("/", StaticFiles(directory=client, html=True))
    return app
