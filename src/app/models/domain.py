"""Typed domain objects shared across CV, OCR, lookup, and the UI."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from app.greek.normalize import search_form


@dataclass(frozen=True)
class BoundingBox:
    """Axis-aligned rectangle in pixel coordinates (inclusive-exclusive)."""

    x1: float
    y1: float
    x2: float
    y2: float

    @property
    def width(self) -> float:
        return max(0.0, self.x2 - self.x1)

    @property
    def height(self) -> float:
        return max(0.0, self.y2 - self.y1)

    @property
    def center(self) -> tuple[float, float]:
        return ((self.x1 + self.x2) / 2.0, (self.y1 + self.y2) / 2.0)

    def contains(self, x: float, y: float) -> bool:
        return self.x1 <= x <= self.x2 and self.y1 <= y <= self.y2

    def as_int_tuple(self) -> tuple[int, int, int, int]:
        return (int(self.x1), int(self.y1), int(self.x2), int(self.y2))

    def inflated(self, pad: float) -> BoundingBox:
        if pad <= 0:
            return self
        return BoundingBox(self.x1 - pad, self.y1 - pad, self.x2 + pad, self.y2 + pad)


@dataclass
class OCRWord:
    text: str
    bbox: BoundingBox
    confidence: float
    line_id: int | None = None
    page_coordinates: bool = True


@dataclass
class HandState:
    detected: bool
    confidence: float = 0.0
    index_tip_x: float | None = None
    index_tip_y: float | None = None

    @property
    def tip(self) -> tuple[float, float] | None:
        if not self.detected or self.index_tip_x is None or self.index_tip_y is None:
            return None
        return (self.index_tip_x, self.index_tip_y)


@dataclass
class MorphologicalAnalysis:
    lemma: str
    pos: str | None = None
    tense: str | None = None
    voice: str | None = None
    mood: str | None = None
    person: int | None = None
    number: str | None = None
    case: str | None = None
    gender: str | None = None
    degree: str | None = None
    source: str | None = None
    rank: int = 1

    def label(self) -> str:
        bits: list[str] = []
        for value in (self.tense, self.voice, self.mood):
            if value:
                bits.append(value.capitalize())
        if self.case:
            bits.append(self.case.capitalize())
        if self.gender:
            bits.append(self.gender)
        person_number = _person_number_label(self.person, self.number)
        if person_number:
            bits.append(person_number)
        if self.degree:
            bits.append(self.degree)
        return " ".join(bits) if bits else "—"

    def to_dict(self) -> dict[str, Any]:
        return {
            "lemma": self.lemma,
            "pos": self.pos,
            "tense": self.tense,
            "voice": self.voice,
            "mood": self.mood,
            "person": self.person,
            "number": self.number,
            "case": self.case,
            "gender": self.gender,
            "degree": self.degree,
            "source": self.source,
            "rank": self.rank,
            "label": self.label(),
        }


def _person_number_label(person: int | None, number: str | None) -> str:
    ordinal = {1: "1st", 2: "2nd", 3: "3rd"}.get(person or 0, str(person or ""))
    return f"{ordinal} {number or ''}".strip()


@dataclass
class LexicalEntry:
    lemma: str
    gloss: str | None = None
    definition: str | None = None
    notes: str | None = None
    source_id: int | None = None
    source_name: str | None = None
    pos: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "lemma": self.lemma,
            "gloss": self.gloss,
            "definition": self.definition,
            "notes": self.notes,
            "source_id": self.source_id,
            "source_name": self.source_name,
            "pos": self.pos,
        }


class ResultState(str, Enum):
    NO_HAND = "NO_HAND"
    NO_WORD = "NO_WORD"
    OCR_UNCERTAIN = "OCR_UNCERTAIN"
    WORD_NOT_FOUND = "WORD_NOT_FOUND"
    MULTIPLE_MORPHOLOGICAL_ANALYSES = "MULTIPLE_MORPHOLOGICAL_ANALYSES"
    LOOKUP_SUCCESS = "LOOKUP_SUCCESS"
    CAMERA_ERROR = "CAMERA_ERROR"
    SELECTED = "SELECTED"


@dataclass
class Confidence:
    ocr: float | None = None
    selection: float | None = None
    morphology: float | None = None

    def to_dict(self) -> dict[str, float | None]:
        return {"ocr": self.ocr, "selection": self.selection, "morphology": self.morphology}


@dataclass
class WordResult:
    surface_form: str
    state: ResultState
    lemma: str | None = None
    morphology: MorphologicalAnalysis | None = None
    definitions: list[LexicalEntry] = field(default_factory=list)
    source: str | None = None
    confidence: Confidence = field(default_factory=Confidence)
    alternatives: list[MorphologicalAnalysis] = field(default_factory=list)
    message: str | None = None
    match_mode: str = "exact"

    def to_event(self) -> dict[str, Any]:
        primary_defs = []
        for entry in self.definitions:
            text = entry.gloss or entry.definition
            if text:
                primary_defs.append(text)
        return {
            "type": "word_selected" if self.state not in {ResultState.NO_WORD, ResultState.NO_HAND} else "word_cleared",
            "state": self.state.value,
            "surface": self.surface_form,
            "lemma": self.lemma,
            "morphology": self.morphology.to_dict() if self.morphology else None,
            "definitions": primary_defs,
            "lexical_entries": [entry.to_dict() for entry in self.definitions],
            "source": self.source,
            "confidence": self.confidence.to_dict(),
            "alternatives": [item.to_dict() for item in self.alternatives],
            "message": self.message,
            "match_mode": self.match_mode,
            "search_key": search_form(self.surface_form) if self.surface_form else "",
        }
