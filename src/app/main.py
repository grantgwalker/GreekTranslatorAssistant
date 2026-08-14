"""ASGI entrypoint for the local Greek reading assistant."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

import uvicorn
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import router
from app.api.websocket import hub, ws_router
from app.config import PROJECT_ROOT, get_settings
from app.logging_setup import configure_logging
from app.pipeline import Pipeline

logger = logging.getLogger(__name__)
FRONTEND_DIR = PROJECT_ROOT / "frontend"


@asynccontextmanager
async def lifespan(app: FastAPI):
    configure_logging()
    settings = get_settings()
    import asyncio

    hub.attach(asyncio.get_running_loop())
    pump = asyncio.create_task(hub.broadcast_forever(), name="ws-pump")
    pipeline = Pipeline(settings, emit=hub.emit)
    app.state.pipeline = pipeline
    pipeline.start()
    logger.info("Greek reader listening on http://%s:%s", settings.host, settings.port)
    try:
        yield
    finally:
        pipeline.stop()
        pump.cancel()


app = FastAPI(title="Greek Reading Assistant", lifespan=lifespan)
app.include_router(router)
app.include_router(ws_router)

if FRONTEND_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")


@app.get("/")
def index() -> FileResponse:
    index_path = FRONTEND_DIR / "index.html"
    return FileResponse(index_path)


def run() -> None:
    settings = get_settings()
    uvicorn.run(
        "app.main:app",
        host=settings.host,
        port=settings.port,
        reload=False,
        factory=False,
    )


if __name__ == "__main__":
    run()
