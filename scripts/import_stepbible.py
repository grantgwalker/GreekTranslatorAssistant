"""Import a Dodson-style or STEP Bible TSV/CSV lexicon (lemma, gloss, definition)."""

from __future__ import annotations

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from app.config import PROJECT_ROOT, get_settings  # noqa: E402
from app.database.ingest import add_lexical_entry, get_or_create_lemma, get_or_create_source  # noqa: E402
from app.database.session import create_schema, make_engine, make_session_factory  # noqa: E402

DODSON_SOURCE = {
    "name": "Dodson Greek Lexicon",
    "version": "public-domain",
    "license": "Public domain",
    "url": "https://github.com/morphgnt/dodson",
    "notes": "Brief NT Greek glosses. Verify the file you import matches a public-domain distribution.",
}


def _open_table(path: Path) -> list[dict[str, str]]:
    text = path.read_text(encoding="utf-8-sig")
    dialect = csv.Sniffer().sniff(text.splitlines()[0][:200], delimiters=",\t")
    reader = csv.DictReader(text.splitlines(), dialect=dialect)
    if reader.fieldnames:
        return list(reader)
    simple = csv.reader(text.splitlines(), dialect=dialect)
    rows = []
    for parts in simple:
        if len(parts) < 2:
            continue
        rows.append({"lemma": parts[0], "gloss": parts[1], "definition": parts[2] if len(parts) > 2 else ""})
    return rows


def _field(row: dict[str, str], *names: str) -> str:
    lower = {key.lower().strip(): value for key, value in row.items() if key}
    for name in names:
        if name in lower and lower[name]:
            return lower[name].strip()
    return ""


def import_dodson_dir(session, path: Path) -> dict[str, int]:
    source = get_or_create_source(session, DODSON_SOURCE)
    files = [path] if path.is_file() else [*path.glob("*.csv"), *path.glob("*.tsv"), *path.glob("*.txt")]
    count = 0
    for file in files:
        for row in _open_table(file):
            lemma_text = _field(row, "lemma", "greek", "headword", "word")
            gloss = _field(row, "gloss", "brief", "english", "short")
            definition = _field(row, "definition", "long", "def", "meaning") or gloss
            if not lemma_text:
                continue
            lemma = get_or_create_lemma(session, lemma_text, None)
            add_lexical_entry(session, lemma, source, gloss or None, definition or None)
            count += 1
    return {"lexical_entries": count}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "path",
        nargs="?",
        default=PROJECT_ROOT / "data" / "raw" / "dodson",
        type=Path,
    )
    args = parser.parse_args()
    if not args.path.exists():
        raise SystemExit(
            f"Lexicon files not found at {args.path}.\n"
            "Place a Dodson CSV/TSV (lemma, gloss, definition) under data/raw/dodson/"
        )
    settings = get_settings()
    engine = make_engine(settings.db_file)
    create_schema(engine)
    factory = make_session_factory(engine)
    with factory() as session:
        stats = import_dodson_dir(session, args.path)
        session.commit()
    print(f"Imported lexicon from {args.path}: {stats}")


if __name__ == "__main__":
    main()
