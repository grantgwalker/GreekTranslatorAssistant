"""Print lexicon coverage statistics."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from sqlalchemy import func, select  # noqa: E402

from app.config import get_settings  # noqa: E402
from app.database.models import Form, FormAnalysis, Lemma, LexicalEntryRow, Source  # noqa: E402
from app.database.session import make_engine, make_session_factory  # noqa: E402


def main() -> None:
    settings = get_settings()
    db_path = settings.db_file
    if not db_path.is_file():
        raise SystemExit(f"Database not found: {db_path}. Run scripts/build_database.py first.")
    engine = make_engine(db_path)
    factory = make_session_factory(engine)
    with factory() as session:
        lemmas = session.scalar(select(func.count()).select_from(Lemma)) or 0
        forms = session.scalar(select(func.count()).select_from(Form)) or 0
        analyses = session.scalar(select(func.count()).select_from(FormAnalysis)) or 0
        entries = session.scalar(select(func.count()).select_from(LexicalEntryRow)) or 0
        sources = session.scalars(select(Source)).all()
        unresolved = (
            session.scalar(
                select(func.count()).select_from(Form).where(~Form.analyses.any())
            )
            or 0
        )
    print(f"Imported lemmas: {lemmas}")
    print(f"Imported forms: {forms}")
    print(f"Morphological analyses: {analyses}")
    print(f"Lexical entries: {entries}")
    print(f"Unresolved forms: {unresolved}")
    print("Sources:")
    for source in sources:
        print(f"  - {source.name} ({source.license})")


if __name__ == "__main__":
    main()
