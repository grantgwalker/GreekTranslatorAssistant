# Architecture

The application is a local FastAPI process that owns the webcam, computer-vision
pipeline, optional Tesseract OCR, and a SQLite lexicon. A browser UI talks to it
over HTTP (MJPEG stream + REST) and a WebSocket for selection events.

## Runtime loop

1. `CameraManager` reads BGR frames (15–30 FPS).
2. MediaPipe Hand Landmarker extracts the index fingertip.
3. Word boxes come from a JSON fixture (demonstrator) or cached Tesseract output.
4. `select_word` hit-tests the fingertip; `StabilizedSelector` requires N agreeing
   frames before the published selection changes.
5. The selected surface form is Unicode-normalized and looked up in SQLite.
6. A `WordResult` is broadcast as `word_selected` / `word_cleared`.

OCR is never run on every frame. It runs on a **background thread** on a timer,
when the page signature changes, or when the user clicks **Scan page**. Hand
tracking keeps going while Tesseract is busy.

Uncertain OCR and fuzzy lexicon hits are labeled `OCR_UNCERTAIN` instead of a
definitive success. Pin in the UI locks the current definition.

## Interfaces

- `OCRProvider.recognize_page(image) -> list[OCRWord]`
- `LexiconService.lookup(surface) -> WordResult`

Camera frames stay on the machine. There is no cloud OCR or telemetry.
