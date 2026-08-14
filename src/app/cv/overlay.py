"""Draw debug overlays onto camera frames."""

from __future__ import annotations

import cv2
import numpy as np

from app.cv.page import PageRegion
from app.models.domain import HandState, OCRWord


def annotate_frame(
    frame: np.ndarray,
    *,
    hand: HandState,
    words: list[OCRWord],
    selected: OCRWord | None,
    region: PageRegion | None,
    debug: bool,
    fps: float | None = None,
    status: str | None = None,
) -> np.ndarray:
    vis = frame.copy()
    if region is not None:
        cv2.rectangle(vis, (region.x1, region.y1), (region.x2, region.y2), (180, 160, 80), 2)

    if debug:
        for word in words:
            x1, y1, x2, y2 = word.bbox.as_int_tuple()
            color = (90, 90, 90)
            cv2.rectangle(vis, (x1, y1), (x2, y2), color, 1)
            conf = int(round(word.confidence * 100))
            cv2.putText(
                vis,
                f"{conf}",
                (x1, max(12, y1 - 4)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.4,
                (180, 180, 180),
                1,
                cv2.LINE_AA,
            )

    if selected is not None:
        x1, y1, x2, y2 = selected.bbox.as_int_tuple()
        cv2.rectangle(vis, (x1, y1), (x2, y2), (40, 200, 90), 2)

    if hand.tip is not None:
        px, py = int(hand.tip[0]), int(hand.tip[1])
        cv2.circle(vis, (px, py), 10, (40, 40, 230), 2)
        cv2.circle(vis, (px, py), 3, (40, 40, 230), -1)

    label_y = 28
    if fps is not None:
        cv2.putText(
            vis,
            f"{fps:.1f} fps",
            (16, label_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (230, 230, 230),
            2,
            cv2.LINE_AA,
        )
        label_y += 28
    if status:
        cv2.putText(
            vis,
            status,
            (16, label_y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (200, 200, 200),
            2,
            cv2.LINE_AA,
        )
    return vis
