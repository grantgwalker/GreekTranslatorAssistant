"""OCR provider interface."""

from __future__ import annotations

from typing import Protocol

import numpy as np

from app.models.domain import OCRWord


class OCRProvider(Protocol):
    def recognize_page(self, image: np.ndarray) -> list[OCRWord]:
        """Return word-level boxes in the image's local pixel coordinates."""
        ...
