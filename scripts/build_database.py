"""Build the local SQLite lexicon from the demo seed and optional raw imports."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from app.config import PROJECT_ROOT, get_settings  # noqa: E402
from app.database.ingest import get_or_create_source, ingest_rows  # noqa: E402
from app.database.seed import SEED_ROWS, SEED_SOURCE  # noqa: E402
from app.database.session import create_schema, make_engine, make_session_factory  # noqa: E402


def main() -> None:
    parser = argparse.ArgumentParser(description="Create and populate greek.db")
    parser.add_argument("--db", type=Path, default=None, help="SQLite path")
    parser.add_argument("--skip-seed", action="store_true")
    parser.add_argument("--morphgnt", type=Path, default=PROJECT_ROOT / "data" / "raw" / "morphgnt")
    parser.add_argument("--dodson", type=Path, default=PROJECT_ROOT / "data" / "raw" / "dodson")
    args = parser.parse_args()

    settings = get_settings()
    db_path = args.db or settings.db_file
    engine = make_engine(db_path)
    create_schema(engine)
    factory = make_session_factory(engine)

    with factory() as session:
        if not args.skip_seed:
            source = get_or_create_source(session, SEED_SOURCE)
            stats = ingest_rows(session, source, SEED_ROWS)
            print(f"Seeded demo lexicon: {stats}")
        if args.morphgnt.exists():
            from import_morphgnt import import_morphgnt_dir

            morph_stats = import_morphgnt_dir(session, args.morphgnt)
            print(f"MorphGNT: {morph_stats}")
        else:
            print(f"No MorphGNT directory at {args.morphgnt} (optional)")
        if args.dodson.exists():
            from import_stepbible import import_dodson_dir

            dodson_stats = import_dodson_dir(session, args.dodson)
            print(f"Dodson/STEP: {dodson_stats}")
        else:
            print(f"No Dodson directory at {args.dodson} (optional)")
        session.commit()

    print(f"Database ready: {db_path}")


if __name__ == "__main__":
    main()
