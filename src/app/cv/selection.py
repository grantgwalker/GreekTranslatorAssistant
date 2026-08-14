"""Fingertip-to-word geometry and temporally stable selection."""

from __future__ import annotations

from app.models.domain import BoundingBox, OCRWord


def distance_to_box(x: float, y: float, box: BoundingBox) -> float:
    """Euclidean distance from a point to the nearest point on/in the box."""
    dx = max(box.x1 - x, 0.0, x - box.x2)
    dy = max(box.y1 - y, 0.0, y - box.y2)
    return (dx * dx + dy * dy) ** 0.5


def distance_to_center(x: float, y: float, box: BoundingBox) -> float:
    cx, cy = box.center
    return ((x - cx) ** 2 + (y - cy) ** 2) ** 0.5


def select_word(
    fingertip: tuple[float, float] | None,
    words: list[OCRWord],
    tolerance_px: float = 24.0,
    padding_px: float = 4.0,
    contact_offset_y: float = -12.0,
) -> tuple[OCRWord | None, float]:
    """
    Return (word, score) for the best match.

    The contact point is shifted up from the index tip so the fingertip pad,
    not the nail landmark, is what hits the printed word.
    """
    if fingertip is None or not words:
        return None, 0.0
    x, y = fingertip[0], fingertip[1] + contact_offset_y
    inside = [word for word in words if word.bbox.inflated(padding_px).contains(x, y)]
    if len(inside) == 1:
        return inside[0], 1.0
    if len(inside) > 1:
        chosen = min(inside, key=lambda word: distance_to_center(x, y, word.bbox))
        return chosen, 0.92

    scored: list[tuple[OCRWord, float]] = []
    for word in words:
        dist = distance_to_box(x, y, word.bbox.inflated(padding_px))
        if dist <= tolerance_px:
            scored.append((word, dist))
    if not scored:
        return None, 0.0
    chosen, dist = min(scored, key=lambda item: item[1])
    score = max(0.4, 1.0 - (dist / max(tolerance_px, 1.0)) * 0.5)
    return chosen, score


class StabilizedSelector:
    """Require N consecutive agreeing frames before changing the published selection."""

    def __init__(self, persist_frames: int = 5) -> None:
        self.persist_frames = max(1, persist_frames)
        self.current: OCRWord | None = None
        self._pending: OCRWord | None = None
        self._count = 0

    @staticmethod
    def _key(word: OCRWord | None) -> str | None:
        if word is None:
            return None
        box = word.bbox.as_int_tuple()
        return f"{word.text}|{box}"

    def update(self, candidate: OCRWord | None) -> OCRWord | None:
        pending_key = self._key(self._pending)
        candidate_key = self._key(candidate)
        current_key = self._key(self.current)

        if candidate_key == current_key:
            self._pending = candidate
            self._count = 0
            if candidate is not None:
                self.current = candidate
            return self.current

        if candidate_key == pending_key:
            self._count += 1
            self._pending = candidate
            if self._count >= self.persist_frames:
                self.current = candidate
                self._count = 0
            return self.current

        self._pending = candidate
        self._count = 1
        return self.current

    def reset(self) -> None:
        self.current = None
        self._pending = None
        self._count = 0
