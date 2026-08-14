"""Page region of interest in frame coordinates."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from app.models.domain import BoundingBox, OCRWord


@dataclass
class PageRegion:
    x1: int
    y1: int
    x2: int
    y2: int

    @property
    def bbox(self) -> BoundingBox:
        return BoundingBox(float(self.x1), float(self.y1), float(self.x2), float(self.y2))

    @property
    def width(self) -> int:
        return max(1, self.x2 - self.x1)

    @property
    def height(self) -> int:
        return max(1, self.y2 - self.y1)

    def clip_to_frame(self, frame: np.ndarray) -> PageRegion:
        h, w = frame.shape[:2]
        return PageRegion(
            x1=int(max(0, min(self.x1, w - 1))),
            y1=int(max(0, min(self.y1, h - 1))),
            x2=int(max(1, min(self.x2, w))),
            y2=int(max(1, min(self.y2, h))),
        )

    def crop(self, frame: np.ndarray) -> np.ndarray:
        region = self.clip_to_frame(frame)
        return frame[region.y1 : region.y2, region.x1 : region.x2]

    def to_frame_bbox(self, local: BoundingBox) -> BoundingBox:
        return BoundingBox(
            x1=self.x1 + local.x1,
            y1=self.y1 + local.y1,
            x2=self.x1 + local.x2,
            y2=self.y1 + local.y2,
        )


def roi_from_settings(
    roi: tuple[float, float, float, float] | None,
    frame_shape: tuple[int, ...],
) -> PageRegion:
    height, width = frame_shape[:2]
    if roi is None:
        return PageRegion(0, 0, width, height)
    x1, y1, x2, y2 = roi
    # Values in 0–1 are treated as normalized; otherwise pixels.
    if max(x1, y1, x2, y2) <= 1.5:
        return PageRegion(
            x1=int(x1 * width),
            y1=int(y1 * height),
            x2=int(x2 * width),
            y2=int(y2 * height),
        )
    return PageRegion(int(x1), int(y1), int(x2), int(y2))


def map_relative_words(
    words: list[dict],
    region: PageRegion,
    coordinate_space: str = "roi_relative",
) -> list[OCRWord]:
    """Map fixture words (relative or pixel) into frame-coordinate OCRWord objects."""
    mapped: list[OCRWord] = []
    for index, item in enumerate(words):
        text = str(item.get("text", "")).strip()
        if not text:
            continue
        if "bbox" in item and len(item["bbox"]) == 4:
            x1, y1, x2, y2 = (float(v) for v in item["bbox"])
            local = BoundingBox(x1, y1, x2, y2)
        else:
            x = float(item["x"])
            y = float(item["y"])
            w = float(item["w"])
            h = float(item["h"])
            local = BoundingBox(x, y, x + w, y + h)

        if coordinate_space == "roi_relative" or max(local.x2, local.y2) <= 1.5:
            local = BoundingBox(
                x1=local.x1 * region.width,
                y1=local.y1 * region.height,
                x2=local.x2 * region.width,
                y2=local.y2 * region.height,
            )
        frame_box = region.to_frame_bbox(local)
        mapped.append(
            OCRWord(
                text=text,
                bbox=frame_box,
                confidence=float(item.get("confidence", 1.0)),
                line_id=item.get("line_id", index),
            )
        )
    return mapped
