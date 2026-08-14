from unittest.mock import patch

import numpy as np

from app.models.domain import BoundingBox
from app.ocr.tesseract import TesseractOCR


def test_tesseract_parses_word_boxes(monkeypatch) -> None:
    fake = {
        "text": ["", "ἐγένετο", ""],
        "conf": ["-1", "96", "-1"],
        "left": [0, 10, 0],
        "top": [0, 20, 0],
        "width": [0, 80, 0],
        "height": [0, 24, 0],
        "line_num": [0, 1, 0],
    }
    ocr = TesseractOCR(min_confidence=40)
    with patch("app.ocr.tesseract.pytesseract.image_to_data", return_value=fake):
        words = ocr.recognize_page(np.zeros((40, 120, 3), dtype=np.uint8))
    assert len(words) == 1
    assert words[0].text == "ἐγένετο"
    assert words[0].bbox == BoundingBox(10, 20, 90, 44)
    assert words[0].confidence == 0.96


def test_tesseract_skips_low_confidence(monkeypatch) -> None:
    fake = {
        "text": ["noise"],
        "conf": ["12"],
        "left": [1],
        "top": [1],
        "width": [10],
        "height": [10],
        "line_num": [1],
    }
    ocr = TesseractOCR(min_confidence=40)
    with patch("app.ocr.tesseract.pytesseract.image_to_data", return_value=fake):
        words = ocr.recognize_page(np.zeros((20, 20, 3), dtype=np.uint8))
    assert words == []
