"""Tesseract word-level OCR for printed Greek."""

from __future__ import annotations

import logging

import numpy as np
import pytesseract

from app.greek.normalize import to_nfc
from app.models.domain import BoundingBox, OCRWord

logger = logging.getLogger(__name__)


class TesseractOCR:
    def __init__(
        self,
        command: str = "",
        lang: str = "grc",
        fallback_lang: str = "ell",
        psm: int = 6,
        min_confidence: float = 40.0,
    ) -> None:
        if command:
            pytesseract.pytesseract.tesseract_cmd = command
        self.lang = lang
        self.fallback_lang = fallback_lang
        self.psm = psm
        self.min_confidence = min_confidence
        self.last_error: str | None = None
        self._active_lang = lang

    def recognize_page(self, image: np.ndarray) -> list[OCRWord]:
        if image is None or image.size == 0:
            return []
        words = self._run(image, self.lang)
        if not words and self.fallback_lang and self.fallback_lang != self.lang:
            logger.info("Tesseract %s returned no words; trying %s", self.lang, self.fallback_lang)
            words = self._run(image, self.fallback_lang)
        return words

    def _run(self, image: np.ndarray, lang: str) -> list[OCRWord]:
        config = f"--psm {self.psm}"
        try:
            data = pytesseract.image_to_data(
                image,
                lang=lang,
                config=config,
                output_type=pytesseract.Output.DICT,
            )
            self.last_error = None
            self._active_lang = lang
        except pytesseract.TesseractError as exc:
            self.last_error = str(exc)
            logger.warning("Tesseract failed (%s): %s", lang, exc)
            return []
        except pytesseract.TesseractNotFoundError as exc:
            self.last_error = (
                "Tesseract is not installed or not on PATH. "
                "Install Tesseract-OCR and the `grc` language data."
            )
            logger.error(self.last_error)
            return []
        except Exception as exc:  # pytesseract may raise OSError
            message = str(exc)
            if "tesseract" in message.lower() or "not found" in message.lower():
                self.last_error = (
                    "Tesseract is not installed or not on PATH. "
                    "Install Tesseract-OCR and the `grc` language data."
                )
            else:
                self.last_error = message
            logger.warning("OCR error: %s", self.last_error)
            return []

        words: list[OCRWord] = []
        n = len(data.get("text", []))
        for i in range(n):
            raw = (data["text"][i] or "").strip()
            if not raw:
                continue
            try:
                conf = float(data["conf"][i])
            except (TypeError, ValueError):
                conf = -1.0
            if conf < self.min_confidence:
                continue
            x, y, w, h = (
                int(data["left"][i]),
                int(data["top"][i]),
                int(data["width"][i]),
                int(data["height"][i]),
            )
            if w <= 1 or h <= 1:
                continue
            line_id = int(data.get("line_num", [0])[i] or 0)
            words.append(
                OCRWord(
                    text=to_nfc(raw),
                    bbox=BoundingBox(float(x), float(y), float(x + w), float(y + h)),
                    confidence=max(0.0, min(conf / 100.0, 1.0)),
                    line_id=line_id,
                    page_coordinates=False,
                )
            )
        return words
