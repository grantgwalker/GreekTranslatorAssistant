"""Live camera → hand → word → lexicon pipeline."""

from __future__ import annotations

import base64
import json
import logging
import threading
import time
from collections.abc import Callable
from pathlib import Path

import cv2
import numpy as np

from app.camera.manager import CameraManager, list_cameras
from app.config import Settings
from app.cv.hand import HandTracker
from app.cv.overlay import annotate_frame
from app.cv.page import PageRegion, map_relative_words, roi_from_settings
from app.cv.selection import StabilizedSelector, select_word
from app.greek.lexicon import LexiconService
from app.models.domain import (
    Confidence,
    HandState,
    OCRWord,
    ResultState,
    WordResult,
)
from app.ocr.tesseract import TesseractOCR

logger = logging.getLogger(__name__)

EventCallback = Callable[[dict], None]


def _load_fixture_words(path: Path) -> list[dict]:
    if not path.is_file():
        logger.warning("Word-box fixture not found: %s", path)
        return []
    payload = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(payload, dict):
        return list(payload.get("words", []))
    return list(payload)


class Pipeline:
    def __init__(self, settings: Settings, emit: EventCallback) -> None:
        self.settings = settings
        self.emit = emit
        self.camera = CameraManager(
            index=settings.camera_index,
            width=settings.camera_width,
            height=settings.camera_height,
            fps=settings.camera_fps,
        )
        self.ocr = TesseractOCR(
            command=settings.tesseract_cmd,
            lang=settings.tesseract_lang,
            fallback_lang=settings.tesseract_fallback_lang,
            psm=settings.tesseract_psm,
            min_confidence=settings.ocr_min_confidence,
        )
        self.lexicon = LexiconService(settings.db_file)
        self.selector = StabilizedSelector(settings.selection_persist_frames)
        self._hand: HandTracker | None = None
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._jpeg = _placeholder_jpeg("Starting camera…")
        self.debug = settings.debug
        self.word_source = "fixture"
        self.scan_requested = False
        self.page_roi: list[float] = list(settings.page_roi)
        self.fixture_raw = _load_fixture_words(settings.word_boxes_file)
        self.ocr_words: list[OCRWord] = []
        self.words: list[OCRWord] = []
        self.hand = HandState(detected=False)
        self.selected: OCRWord | None = None
        self.result: WordResult | None = None
        self.fps = 0.0
        self.ocr_ms: float | None = None
        self.last_ocr_error: str | None = None
        self.status = "starting"
        self._prev_signature: np.ndarray | None = None
        self._last_ocr_time = 0.0
        self._last_selection_key: str | None = None
        self._last_hand_emit = 0.0
        self.cameras = [{"index": c.index, "width": c.width, "height": c.height} for c in list_cameras()]
        self._ocr_busy = False
        self._ocr_lock = threading.Lock()
        self._raw_frame: np.ndarray | None = None

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="pipeline", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=3.0)
        self.camera.release()
        if self._hand is not None:
            self._hand.close()

    def jpeg_bytes(self) -> bytes:
        with self._lock:
            return self._jpeg

    def snapshot(self) -> dict:
        with self._lock:
            selected = self.selected
            result = self.result
            return {
                "status": self.status,
                "debug": self.debug,
                "word_source": self.word_source,
                "fps": self.fps,
                "ocr_ms": self.ocr_ms,
                "camera_index": self.camera.index,
                "camera_connected": self.camera.connected,
                "camera_error": self.camera.last_error,
                "ocr_error": self.last_ocr_error or self.ocr.last_error,
                "lexicon_available": self.lexicon.available,
                "lexicon_error": self.lexicon.last_error,
                "ocr_busy": self._ocr_busy,
                "alerts": self._alerts(),
                "page_roi": list(self.page_roi),
                "word_count": len(self.words),
                "hand": {
                    "detected": self.hand.detected,
                    "confidence": self.hand.confidence,
                    "x": self.hand.index_tip_x,
                    "y": self.hand.index_tip_y,
                },
                "selected": selected.text if selected else None,
                "result": result.to_event() if result else None,
                "cameras": list(self.cameras),
            }

    def set_camera(self, index: int) -> None:
        self.camera.index = index
        self.camera.open()
        self.cameras = [{"index": c.index, "width": c.width, "height": c.height} for c in list_cameras()]
        self.emit({"type": "system_status", "status": f"camera {index}"})

    def set_roi(self, roi: list[float]) -> None:
        self.page_roi = roi
        self.ocr_words = []
        self._prev_signature = None
        self.selector.reset()

    def request_scan(self) -> None:
        self.scan_requested = True
        self.word_source = "ocr"

    def capture_still(self) -> dict:
        """Freeze the last unannotated frame, OCR the page ROI, return JPEG + boxes."""
        with self._lock:
            frame = None if self._raw_frame is None else self._raw_frame.copy()
        if frame is None:
            raise RuntimeError("No camera frame yet. Wait until the live view is showing.")
        return self.ocr_image(frame, apply_page_roi=True)

    def ocr_uploaded_bytes(self, data: bytes) -> dict:
        """Decode an uploaded still and OCR the full image (ignore camera ROI)."""
        if not data:
            raise RuntimeError("The uploaded file is empty.")
        array = np.frombuffer(data, dtype=np.uint8)
        frame = cv2.imdecode(array, cv2.IMREAD_COLOR)
        if frame is None:
            raise RuntimeError("Could not read that image. Use a JPEG, PNG, or WebP file.")
        return self.ocr_image(frame, apply_page_roi=False)

    def ocr_image(self, frame: np.ndarray, apply_page_roi: bool = True) -> dict:
        """OCR a BGR still and return JPEG + word boxes in image pixel coordinates."""
        if apply_page_roi:
            region = roi_from_settings(
                tuple(self.page_roi) if len(self.page_roi) == 4 else None,
                frame.shape,
            )
        else:
            height, width = frame.shape[:2]
            region = PageRegion(0, 0, width, height)
        if region.width < 40 or region.height < 40:
            raise RuntimeError("Page region is too small. Recalibrate the printed page.")
        crop = region.crop(frame)
        t0 = time.perf_counter()
        local_words = self.ocr.recognize_page(crop)
        elapsed_ms = (time.perf_counter() - t0) * 1000.0
        mapped = [
            OCRWord(
                text=word.text,
                bbox=region.to_frame_bbox(word.bbox),
                confidence=word.confidence,
                line_id=word.line_id,
                page_coordinates=True,
            )
            for word in local_words
        ]
        error = self.ocr.last_error
        if not mapped and error is None:
            error = "No Greek words found in the page region. Check lighting or try a clearer image."
        with self._ocr_lock:
            self.ocr_ms = elapsed_ms
            self.last_ocr_error = error
            self.ocr_words = mapped
            self.word_source = "ocr"
        ok, encoded = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 85])
        if not ok:
            raise RuntimeError("Could not encode the captured frame.")
        height, width = frame.shape[:2]
        return {
            "width": int(width),
            "height": int(height),
            "jpeg_base64": base64.b64encode(encoded.tobytes()).decode("ascii"),
            "ocr_ms": elapsed_ms,
            "error": error,
            "words": [
                {
                    "text": word.text,
                    "bbox": list(word.bbox.as_int_tuple()),
                    "confidence": word.confidence,
                }
                for word in mapped
            ],
        }

    def _ensure_hand(self) -> HandTracker | None:
        if self._hand is not None:
            return self._hand
        try:
            self._hand = HandTracker(self.settings.hand_model_file)
            return self._hand
        except Exception as exc:
            logger.exception("Hand tracker init failed: %s", exc)
            self.status = f"hand tracker unavailable: {exc}"
            return None

    def _run(self) -> None:
        self.camera.open()
        self._ensure_hand()
        self.emit({"type": "system_status", "status": "running"})
        frame_times: list[float] = []
        while not self._stop.is_set():
            t0 = time.perf_counter()
            frame = self.camera.read()
            if frame is None:
                self.status = self.camera.last_error or "CAMERA_ERROR"
                placeholder = _placeholder_jpeg(self.status)
                with self._lock:
                    self._jpeg = placeholder
                self.emit({"type": "error", "state": ResultState.CAMERA_ERROR.value, "message": self.status})
                time.sleep(0.4)
                continue

            with self._lock:
                self._raw_frame = frame.copy()

            region = roi_from_settings(
                tuple(self.page_roi) if len(self.page_roi) == 4 else None,
                frame.shape,
            )
            tracker = self._ensure_hand()
            hand = tracker.process(frame) if tracker else HandState(detected=False)
            self._maybe_ocr(frame, region)
            words = self._current_words(region)
            candidate, score = select_word(
                hand.tip,
                words,
                tolerance_px=self.settings.selection_tolerance_px,
                padding_px=self.settings.selection_padding_px,
                contact_offset_y=self.settings.selection_contact_offset_y,
            )
            selected = self.selector.update(candidate)
            result = self._result_for(hand, selected, score)

            elapsed = time.perf_counter() - t0
            frame_times.append(elapsed)
            frame_times = frame_times[-30:]
            fps = 1.0 / (sum(frame_times) / len(frame_times)) if frame_times else 0.0

            vis = annotate_frame(
                frame,
                hand=hand,
                words=words,
                selected=selected,
                region=region,
                debug=self.debug,
                fps=fps,
                status=self.status,
            )
            ok, encoded = cv2.imencode(".jpg", vis, [int(cv2.IMWRITE_JPEG_QUALITY), 72])
            if ok:
                with self._lock:
                    self._jpeg = encoded.tobytes()
                    self.hand = hand
                    self.words = words
                    self.selected = selected
                    self.result = result
                    self.fps = fps
                    self.status = "running"

            self._emit_live(hand, result, selected)

    def _current_words(self, region: PageRegion) -> list[OCRWord]:
        if self.word_source == "ocr" and self.ocr_words:
            return self.ocr_words
        return map_relative_words(self.fixture_raw, region, coordinate_space="roi_relative")

    def _maybe_ocr(self, frame: np.ndarray, region: PageRegion) -> None:
        if self.word_source != "ocr" and not self.scan_requested:
            return
        if region.width < 40 or region.height < 40:
            self.last_ocr_error = "Page region is too small. Recalibrate the printed page."
            self.scan_requested = False
            return
        crop = region.crop(frame)
        if crop.size == 0:
            self.last_ocr_error = "Page region is empty."
            self.scan_requested = False
            return
        signature = _signature(crop)
        now = time.monotonic()
        interval = self.settings.ocr_interval_seconds
        due = interval > 0 and (now - self._last_ocr_time) >= interval
        changed = _page_changed(
            self._prev_signature, signature, self.settings.ocr_page_change_threshold
        )
        if not (self.scan_requested or due or (changed and self.word_source == "ocr")):
            return
        if self._ocr_busy:
            return
        self._ocr_busy = True
        self.scan_requested = False
        self.word_source = "ocr"
        self.status = "OCR scanning…"
        crop_copy = crop.copy()
        worker = threading.Thread(
            target=self._ocr_worker,
            args=(crop_copy, region, signature),
            name="ocr",
            daemon=True,
        )
        worker.start()

    def _ocr_worker(self, crop: np.ndarray, region: PageRegion, signature: np.ndarray) -> None:
        t0 = time.perf_counter()
        try:
            local_words = self.ocr.recognize_page(crop)
            mapped = [
                OCRWord(
                    text=word.text,
                    bbox=region.to_frame_bbox(word.bbox),
                    confidence=word.confidence,
                    line_id=word.line_id,
                    page_coordinates=True,
                )
                for word in local_words
            ]
            elapsed_ms = (time.perf_counter() - t0) * 1000.0
            error = self.ocr.last_error
            if not mapped and error is None:
                error = "No Greek words found in the page region. Check lighting or recalibrate."
            with self._ocr_lock:
                self.ocr_ms = elapsed_ms
                self.last_ocr_error = error
                self.ocr_words = mapped
                self._prev_signature = signature
                self._last_ocr_time = time.monotonic()
            self.emit(
                {
                    "type": "ocr_update",
                    "word_count": len(mapped),
                    "ocr_ms": elapsed_ms,
                    "error": error,
                    "words": [
                        {
                            "text": word.text,
                            "bbox": list(word.bbox.as_int_tuple()),
                            "confidence": word.confidence,
                        }
                        for word in mapped
                    ],
                }
            )
        except Exception as exc:
            logger.exception("OCR worker failed")
            self.last_ocr_error = str(exc)
            self.emit({"type": "error", "state": "OCR_ERROR", "message": str(exc)})
        finally:
            self._ocr_busy = False
            if self.status == "OCR scanning…":
                self.status = "running"

    def _alerts(self) -> list[dict[str, str]]:
        alerts: list[dict[str, str]] = []
        if not self.camera.connected:
            alerts.append(
                {"level": "bad", "text": self.camera.last_error or "Camera disconnected."}
            )
        if self.last_ocr_error or self.ocr.last_error:
            alerts.append({"level": "warn", "text": self.last_ocr_error or self.ocr.last_error or ""})
        if not self.lexicon.available:
            alerts.append(
                {"level": "warn", "text": self.lexicon.last_error or "Lexicon database is missing."}
            )
        return [item for item in alerts if item["text"]]

    def _result_for(
        self, hand: HandState, selected: OCRWord | None, score: float
    ) -> WordResult | None:
        if not self.camera.connected:
            return WordResult(
                surface_form="",
                state=ResultState.CAMERA_ERROR,
                message=self.camera.last_error,
            )
        if not hand.detected:
            return WordResult(surface_form="", state=ResultState.NO_HAND, message="No hand detected.")
        if selected is None:
            return WordResult(surface_form="", state=ResultState.NO_WORD, message="No word selected.")
        looked = self.lexicon.lookup(selected.text, ocr_confidence=selected.confidence)
        looked.confidence.selection = score
        looked.confidence.ocr = selected.confidence
        low_ocr = self.word_source == "ocr" and selected.confidence < 0.45
        if low_ocr and looked.state == ResultState.LOOKUP_SUCCESS:
            looked.state = ResultState.OCR_UNCERTAIN
            looked.message = f"OCR uncertain: {selected.text}"
        if looked.state == ResultState.SELECTED:
            looked.surface_form = selected.text
        return looked

    def _emit_live(self, hand: HandState, result: WordResult | None, selected: OCRWord | None) -> None:
        now = time.monotonic()
        if now - self._last_hand_emit >= 0.04:
            self._last_hand_emit = now
            self.emit(
                {
                    "type": "hand_state",
                    "detected": hand.detected,
                    "confidence": hand.confidence,
                    "x": hand.index_tip_x,
                    "y": hand.index_tip_y,
                }
            )
        key = selected.text if selected else None
        state = result.state.value if result else ResultState.NO_WORD.value
        selection_key = f"{key}|{state}"
        if selection_key == self._last_selection_key:
            return
        self._last_selection_key = selection_key
        if result is None or result.state in {ResultState.NO_HAND, ResultState.NO_WORD}:
            self.emit(
                {
                    "type": "word_cleared",
                    "state": state,
                    "message": result.message if result else "No word selected.",
                }
            )
            return
        event = result.to_event()
        self.emit(event)


def _signature(image: np.ndarray) -> np.ndarray:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    small = cv2.resize(gray, (64, 64), interpolation=cv2.INTER_AREA)
    return small.astype(np.float32)


def _page_changed(prev: np.ndarray | None, current: np.ndarray, threshold: float) -> bool:
    if prev is None:
        return True
    return float(np.mean(np.abs(prev - current))) > threshold


def _placeholder_jpeg(message: str) -> bytes:
    canvas = np.zeros((480, 854, 3), dtype=np.uint8)
    canvas[:] = (32, 28, 24)
    cv2.putText(
        canvas,
        message[:60],
        (24, 240),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.7,
        (220, 220, 220),
        2,
        cv2.LINE_AA,
    )
    ok, encoded = cv2.imencode(".jpg", canvas)
    return encoded.tobytes() if ok else b""
