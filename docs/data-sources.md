# Data sources

Raw datasets belong in `data/raw/` and are **not** committed. Import them with
the scripts in `scripts/`. License metadata is stored in the `sources` table.

## Demo seed (always available)

`src/app/database/seed.py` loads a handful of Koine forms (including ἐγένετο /
γίνομαι) so the app and tests work without downloading corpora.

## MorphGNT SBLGNT (Biblical / Koine morphology)

- Location after clone: `data/raw/morphgnt/`
- Upstream: https://github.com/morphgnt/sblgnt
- Morphology license: CC BY-SA 3.0
- Greek text: SBL Greek New Testament license (SBL / Logos). Follow that license
  if you redistribute the text; this project does not bundle it.

Import:

```text
python scripts/import_morphgnt.py data/raw/morphgnt
```

## Dodson Greek Lexicon (public domain glosses)

- Location: `data/raw/dodson/` as CSV/TSV with lemma + gloss columns
- Typical upstream: https://github.com/morphgnt/dodson
- License: public domain (verify the copy you download)

Import:

```text
python scripts/import_stepbible.py data/raw/dodson
```

## Classical Greek

Perseus / AGLDT importers are intentionally not part of the first lexicon drop.
Keep source attribution if you add them later; do not collapse Classical and
Koine entries into one undifferentiated gloss.

## Build

```text
python scripts/build_database.py
python scripts/validate_database.py
```
