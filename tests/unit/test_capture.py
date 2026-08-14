from unittest.mock import MagicMock

import cv2
import numpy as np

from app.config import Settings
from app.models.domain import BoundingBox, OCRWord
from app.pipeline import Pipeline


def test_capture_still_returns_jpeg_and_word_boxes(tmp_path) -> None:
    settings = Settings(db_path=str(tmp_path / "missing.db"), debug=False)
    pipeline = Pipeline(settings, emit=lambda _event: None)
    pipeline._raw_frame = np.zeros((120, 200, 3), dtype=np.uint8)
    pipeline.ocr.recognize_page = MagicMock(
        return_value=[
            OCRWord("ἐγένετο", BoundingBox(10, 20, 80, 50), 0.91, line_id=1),
        ]
    )
    pipeline.ocr.last_error = None

    payload = pipeline.capture_still()

    assert payload["width"] == 200
    assert payload["height"] == 120
    assert payload["jpeg_base64"]
    assert payload["words"][0]["text"] == "ἐγένετο"
    assert payload["words"][0]["bbox"] == [10, 20, 80, 50]
    pipeline.ocr.recognize_page.assert_called_once()


def test_capture_still_requires_a_frame(tmp_path) -> None:
    settings = Settings(db_path=str(tmp_path / "missing.db"), debug=False)
    pipeline = Pipeline(settings, emit=lambda _event: None)
    try:
        pipeline.capture_still()
        raise AssertionError("expected RuntimeError")
    except RuntimeError as exc:
        assert "No camera frame" in str(exc)


def test_ocr_uploaded_bytes_uses_full_image(tmp_path) -> None:
    settings = Settings(db_path=str(tmp_path / "missing.db"), debug=False)
    pipeline = Pipeline(settings, emit=lambda _event: None)
    pipeline.page_roi = [0.1, 0.1, 0.2, 0.2]
    pipeline.ocr.recognize_page = MagicMock(
        return_value=[
            OCRWord("λόγος", BoundingBox(5, 6, 40, 30), 0.88, line_id=1),
        ]
    )
    pipeline.ocr.last_error = None
    ok, encoded = cv2.imencode(".png", np.zeros((80, 100, 3), dtype=np.uint8))
    assert ok

    payload = pipeline.ocr_uploaded_bytes(encoded.tobytes())

    assert payload["width"] == 100
    assert payload["height"] == 80
    assert payload["words"][0]["text"] == "λόγος"
    assert payload["words"][0]["bbox"] == [5, 6, 40, 30]
    crop = pipeline.ocr.recognize_page.call_args[0][0]
    assert crop.shape[0] == 80
    assert crop.shape[1] == 100


def test_ocr_uploaded_bytes_rejects_garbage(tmp_path) -> None:
    settings = Settings(db_path=str(tmp_path / "missing.db"), debug=False)
    pipeline = Pipeline(settings, emit=lambda _event: None)
    try:
        pipeline.ocr_uploaded_bytes(b"not-an-image")
        raise AssertionError("expected RuntimeError")
    except RuntimeError as exc:
        assert "Could not read" in str(exc)
