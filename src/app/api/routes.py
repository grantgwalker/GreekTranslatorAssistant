"""HTTP routes: stream, status, calibration, camera, OCR scan."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator

from fastapi import APIRouter, File, HTTPException, Request, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from app.camera.manager import list_cameras

router = APIRouter()


class RoiPayload(BaseModel):
    roi: list[float] = Field(min_length=4, max_length=4)


class CameraPayload(BaseModel):
    index: int


class SourcePayload(BaseModel):
    source: str


def _pipeline(request: Request):
    pipeline = getattr(request.app.state, "pipeline", None)
    if pipeline is None:
        raise HTTPException(status_code=503, detail="Pipeline is not running")
    return pipeline


@router.get("/api/health")
def health() -> dict:
    return {"ok": True}


@router.get("/api/status")
def status(request: Request) -> dict:
    return _pipeline(request).snapshot()


@router.get("/api/cameras")
def cameras() -> dict:
    found = list_cameras()
    return {
        "cameras": [
            {"index": item.index, "width": item.width, "height": item.height}
            for item in found
        ]
    }


@router.post("/api/camera")
def set_camera(payload: CameraPayload, request: Request) -> dict:
    _pipeline(request).set_camera(payload.index)
    return {"ok": True, "index": payload.index}


@router.post("/api/calibration")
def set_calibration(payload: RoiPayload, request: Request) -> dict:
    roi = [float(v) for v in payload.roi]
    _pipeline(request).set_roi(roi)
    from app.config import save_page_roi

    save_page_roi(roi)
    return {"ok": True, "roi": roi}


@router.get("/api/lookup")
def lookup_word(q: str, request: Request) -> dict:
    surface = q.strip()
    if not surface:
        raise HTTPException(status_code=400, detail="q is required")
    result = _pipeline(request).lexicon.lookup(surface)
    return result.to_event()


@router.post("/api/ocr/scan")
def scan(request: Request) -> dict:
    _pipeline(request).request_scan()
    return {"ok": True}


@router.post("/api/capture")
def capture(request: Request) -> dict:
    try:
        return _pipeline(request).capture_still()
    except RuntimeError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/api/upload")
async def upload_page(request: Request, file: UploadFile = File(...)) -> dict:
    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="The uploaded file is empty.")
    try:
        return _pipeline(request).ocr_uploaded_bytes(data)
    except RuntimeError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/debug")
def set_debug(request: Request, enabled: bool = True) -> dict:
    pipeline = _pipeline(request)
    pipeline.debug = enabled
    return {"ok": True, "debug": enabled}


@router.post("/api/word-source")
def set_word_source(payload: SourcePayload, request: Request) -> dict:
    source = payload.source.strip().lower()
    if source not in {"fixture", "ocr"}:
        raise HTTPException(status_code=400, detail="source must be fixture or ocr")
    pipeline = _pipeline(request)
    pipeline.word_source = source
    pipeline.selector.reset()
    return {"ok": True, "source": source}


@router.get("/stream")
async def stream(request: Request) -> StreamingResponse:
    pipeline = _pipeline(request)

    async def frames() -> AsyncIterator[bytes]:
        while True:
            if await request.is_disconnected():
                break
            jpeg = pipeline.jpeg_bytes()
            yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpeg + b"\r\n"
            await asyncio.sleep(1 / 24)

    return StreamingResponse(frames(), media_type="multipart/x-mixed-replace; boundary=frame")
