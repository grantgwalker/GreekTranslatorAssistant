from pathlib import Path

from app.database.ingest import get_or_create_source, ingest_rows
from app.database.queries import lookup_form
from app.database.session import create_schema, make_engine, make_session_factory
from app.greek.morphgnt import parse_morphgnt_line
from app.models.domain import ResultState


def test_import_sample_morphgnt_file(tmp_path) -> None:
    path = Path("tests/fixtures/sample_morphgnt.txt")
    rows = []
    for line in path.read_text(encoding="utf-8").splitlines():
        parsed = parse_morphgnt_line(line)
        if parsed:
            rows.append(parsed)
    assert len(rows) == 2
    engine = make_engine(tmp_path / "morph.db")
    create_schema(engine)
    factory = make_session_factory(engine)
    with factory() as session:
        source = get_or_create_source(
            session,
            {
                "name": "MorphGNT fixture",
                "license": "CC BY-SA 3.0",
                "url": "https://github.com/morphgnt/sblgnt",
            },
        )
        ingest_rows(session, source, rows)
        session.commit()
        result = lookup_form(session, "ἐγένετο")
        assert result.state == ResultState.LOOKUP_SUCCESS
        assert result.morphology is not None
        assert result.morphology.tense == "aorist"
        # MorphGNT lemma is unaccented in this fixture line
        assert result.lemma in {"γινομαι", "γίνομαι"}
