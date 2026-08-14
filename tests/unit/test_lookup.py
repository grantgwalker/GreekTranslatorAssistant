from app.database.ingest import get_or_create_source, ingest_rows
from app.database.queries import lookup_form
from app.database.seed import SEED_ROWS, SEED_SOURCE
from app.database.session import create_schema, make_engine, make_session_factory
from app.models.domain import ResultState


def _session(tmp_path):
    engine = make_engine(tmp_path / "test.db")
    create_schema(engine)
    factory = make_session_factory(engine)
    session = factory()
    source = get_or_create_source(session, SEED_SOURCE)
    ingest_rows(session, source, SEED_ROWS)
    session.commit()
    return session


def test_egeneto_resolves_to_ginomai(tmp_path) -> None:
    session = _session(tmp_path)
    result = lookup_form(session, "ἐγένετο")
    assert result.lemma == "γίνομαι"
    assert result.match_mode == "exact"
    assert result.morphology is not None
    assert result.morphology.tense == "aorist"
    assert result.morphology.voice == "middle"
    assert result.morphology.mood == "indicative"
    assert result.morphology.person == 3
    assert result.definitions
    assert result.source
    session.close()


def test_search_form_matches_undiacriticized(tmp_path) -> None:
    session = _session(tmp_path)
    result = lookup_form(session, "εγενετο")
    assert result.state != ResultState.WORD_NOT_FOUND
    assert result.lemma == "γίνομαι"
    session.close()


def test_unknown_form(tmp_path) -> None:
    session = _session(tmp_path)
    result = lookup_form(session, "ζζζζζ")
    assert result.state == ResultState.WORD_NOT_FOUND
    session.close()


def test_latin_ocr_lookalike_is_uncertain(tmp_path) -> None:
    session = _session(tmp_path)
    result = lookup_form(session, "egeneto")
    assert result.lemma == "γίνομαι"
    assert result.match_mode == "fuzzy"
    assert result.state == ResultState.OCR_UNCERTAIN
    assert result.message
    session.close()


def test_multiple_analyses_for_autou(tmp_path) -> None:
    session = _session(tmp_path)
    result = lookup_form(session, "αὐτοῦ")
    assert result.state == ResultState.MULTIPLE_MORPHOLOGICAL_ANALYSES
    assert result.alternatives
    session.close()
