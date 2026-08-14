"""WebSocket hub for live hand/word events."""

from __future__ import annotations

import asyncio
import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

logger = logging.getLogger(__name__)

ws_router = APIRouter()


class Hub:
    def __init__(self) -> None:
        self.clients: set[WebSocket] = set()
        self.queue: asyncio.Queue[dict] | None = None
        self.loop: asyncio.AbstractEventLoop | None = None

    def attach(self, loop: asyncio.AbstractEventLoop) -> None:
        self.loop = loop
        self.queue = asyncio.Queue(maxsize=256)

    def emit(self, event: dict) -> None:
        if self.loop is None or self.queue is None:
            return
        def _put() -> None:
            assert self.queue is not None
            try:
                self.queue.put_nowait(event)
            except asyncio.QueueFull:
                try:
                    self.queue.get_nowait()
                except asyncio.QueueEmpty:
                    pass
                try:
                    self.queue.put_nowait(event)
                except asyncio.QueueFull:
                    pass

        self.loop.call_soon_threadsafe(_put)

    async def broadcast_forever(self) -> None:
        assert self.queue is not None
        while True:
            event = await self.queue.get()
            stale: list[WebSocket] = []
            for client in list(self.clients):
                try:
                    await client.send_json(event)
                except Exception:
                    stale.append(client)
            for client in stale:
                self.clients.discard(client)


hub = Hub()


@ws_router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await websocket.accept()
    hub.clients.add(websocket)
    logger.info("WebSocket client connected (%s total)", len(hub.clients))
    try:
        while True:
            message = await websocket.receive_json()
            await _handle_client_message(websocket, message)
    except WebSocketDisconnect:
        pass
    except Exception:
        logger.debug("WebSocket client disconnected with error", exc_info=True)
    finally:
        hub.clients.discard(websocket)


async def _handle_client_message(websocket: WebSocket, message: dict) -> None:
    msg_type = message.get("type")
    pipeline = websocket.app.state.pipeline
    if msg_type == "start":
        await websocket.send_json({"type": "system_status", "status": "running"})
    elif msg_type == "stop":
        await websocket.send_json({"type": "system_status", "status": "idle"})
    elif msg_type == "calibration_changed":
        roi = message.get("roi") or []
        if len(roi) == 4:
            pipeline.set_roi([float(v) for v in roi])
    elif msg_type == "request_details":
        await websocket.send_json(pipeline.snapshot())
    elif msg_type == "scan":
        pipeline.request_scan()
