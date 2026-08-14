# GreekTranslatorAssistant

Local camera-based Greek reading assistant for printed Biblical/Koine and Classical
Greek. Point at a word under an overhead webcam; the app highlights it and shows
lemma, morphology, and a gloss from a local SQLite lexicon. Camera frames never
leave the machine.

## Requirements

- Python 3.11 or 3.12 recommended (3.13+ may lack MediaPipe wheels)
- A USB webcam
- Optional: [Tesseract OCR](https://github.com/tesseract-ocr/tesseract) with `grc`
  (Ancient Greek) language data

## Setup

```text
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
python scripts/build_database.py
```

MediaPipe will download `hand_landmarker.task` into `data/models/` on first run.

## Run

```text
python -m app.main
```

Open http://127.0.0.1:8000

List cameras:

```text
python scripts/list_cameras.py
```

## First-run workflow

1. Choose the overhead camera in the UI.
2. Place a printed Greek page in view (or use the demo boxes overlay).
3. Calibrate the page rectangle if needed.
4. Point with your index finger. Selection updates after a few stable frames.
5. When Tesseract is installed, click **Scan page** to replace demo boxes with OCR.
6. **Pin definition** holds the current lemma while you keep reading.
7. Click a word in **Recent words** to look it up again without pointing.

## Tests

```text
pytest
```

Tests do not require a live webcam.

## Configuration

See `config.toml` and `.env.example`. Docs:

- [Architecture](docs/architecture.md)
- [Calibration](docs/calibration.md)
- [Data sources and licenses](docs/data-sources.md)
