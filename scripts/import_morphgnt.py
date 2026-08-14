"""Import MorphGNT SBLGNT morphology files into SQLite."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from app.config import PROJECT_ROOT, get_settings  # noqa: E402
from app.database.ingest import get_or_create_source, ingest_rows  # noqa: E402
from app.database.session import create_schema, make_engine, make_session_factory  # noqa: E402
from app.greek.morphgnt import parse_morphgnt_line  # noqa: E402

MORPHGNT_SOURCE = {
    "name": "MorphGNT SBLGNT",
    "version": "sblgnt",
    "license": "Morphology: CC BY-SA 3.0. SBLGNT text: SBLGNT license (Society of Biblical Literature / Logos).",
    "url": "https://github.com/morphgnt/sblgnt",
    "notes": "Biblical/Koine Greek morphology. Do not redistribute SBLGNT text contrary to its license.",
}


def load_morphgnt_rows(path: Path) -> list[dict]:
    rows: list[dict] = []
    files = [path] if path.is_file() else sorted(path.glob("*.txt"))
    for file in files:
        for line in file.read_text(encoding="utf-8").splitlines():
            parsed = parse_morphgnt_line(line)
            if parsed:
                rows.append(parsed)
    return rows


def import_morphgnt_dir(session, path: Path) -> dict[str, int]:
    source = get_or_create_source(session, MORPHGNT_SOURCE)
    rows = load_morphgnt_rows(path)
    return ingest_rows(session, source, rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "path",
        nargs="?",
        default=PROJECT_ROOT / "data" / "raw" / "morphgnt",
        type=Path,
    )
    args = parser.parse_args()
    if not args.path.exists():
        raise SystemExit(
            f"MorphGNT files not found at {args.path}.\n"
            "Clone https://github.com/morphgnt/sblgnt into data/raw/morphgnt/"
        )
    settings = get_settings()
    engine = make_engine(settings.db_file)
    create_schema(engine)
    factory = make_session_factory(engine)
    with factory() as session:
        stats = import_morphgnt_dir(session, args.path)
        session.commit()
    print(f"Imported MorphGNT from {args.path}: {stats}")


if __name__ == "__main__":
    main()
