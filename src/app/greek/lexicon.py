"""Lexicon facade used by the live pipeline."""

from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session, sessionmaker

from app.database.queries import lookup_form
from app.database.session import create_schema, make_engine, make_session_factory
from app.models.domain import Confidence, ResultState, WordResult


class LexiconService:
    def __init__(self, db_path: Path) -> None:
        self.db_path = db_path
        self._factory: sessionmaker[Session] | None = None
        self.available = False
        self.last_error: str | None = None
        self._connect()

    def _connect(self) -> None:
        if not self.db_path.is_file():
            self.available = False
            self.last_error = f"Lexicon database not found at {self.db_path}"
            return
        try:
            engine = make_engine(self.db_path)
            create_schema(engine)
            self._factory = make_session_factory(engine)
            self.available = True
            self.last_error = None
        except Exception as exc:
            self.available = False
            self.last_error = str(exc)

    def lookup(self, surface: str, ocr_confidence: float | None = None) -> WordResult:
        if not self.available or self._factory is None:
            return WordResult(
                surface_form=surface,
                state=ResultState.SELECTED,
                message=self.last_error or "Lexicon is not available",
                confidence=Confidence(ocr=ocr_confidence),
            )
        with self._factory() as session:
            return lookup_form(session, surface, ocr_confidence=ocr_confidence)
