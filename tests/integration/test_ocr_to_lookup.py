"""OCR word → normalize → morphology → lemma → definition, without a camera."""

from app.database.ingest import get_or_create_source, ingest_rows
from app.database.queries import lookup_form
from app.database.seed import SEED_ROWS, SEED_SOURCE
from app.database.session import create_schema, make_engine, make_session_factory
from app.greek.normalize import forms_for_lookup
from app.models.domain import BoundingBox, OCRWord, ResultState


def test_ocr_word_to_lexicon(tmp_path) -> None:
    engine = make_engine(tmp_path / "lex.db")
    create_schema(engine)
    factory = make_session_factory(engine)
    with factory() as session:
        ingest_rows(session, get_or_create_source(session, SEED_SOURCE), SEED_ROWS)
        session.commit()
        ocr_word = OCRWord(
            text="ἐγένετο",
            bbox=BoundingBox(10, 10, 80, 40),
            confidence=0.96,
            line_id=1,
        )
        display, normalized, key = forms_for_lookup(ocr_word.text)
        assert display == "ἐγένετο"
        assert key == "εγενετο"
        result = lookup_form(session, ocr_word.text, ocr_confidence=ocr_word.confidence)
        assert result.state == ResultState.LOOKUP_SUCCESS
        assert result.lemma == "γίνομαι"
        assert result.confidence.ocr == 0.96
        event = result.to_event()
        assert event["type"] == "word_selected"
        assert event["morphology"]["mood"] == "indicative"
