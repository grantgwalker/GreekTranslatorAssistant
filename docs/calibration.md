# Camera and page calibration

## Hardware

Mount a USB webcam above the desk so a printed Greek page fills most of the
frame. 1080p is preferred. Overhead lighting without heavy glare helps Tesseract.

## Select a camera

The UI camera dropdown lists indexes discovered by OpenCV. You can also run:

```text
python scripts/list_cameras.py
```

Set `GREEK_READER_CAMERA_INDEX` or `[camera] index` in `config.toml`.

## Page region

1. Click **Calibrate page**.
2. Drag a rectangle on the video covering the printed text.
3. The ROI is saved to `config.toml` as normalized 0–1 coordinates.

**Full frame** clears the ROI.

Word boxes (demo fixture or OCR) are interpreted inside this rectangle.

## Demo boxes vs OCR

- **Demo boxes** load `fixtures/demo_word_boxes.json` (`ὁ ἄνθρωπος ἐστὶν ἀγαθός`)
  so pointing can be tested before Tesseract is installed.
- **Scan page** runs Tesseract on the ROI and switches to OCR boxes.

## Tesseract

Install Tesseract OCR and the Ancient Greek (`grc`) trained data. On Windows,
the default install path is often:

`C:\Program Files\Tesseract-OCR\tesseract.exe`

If it is not on PATH, set `GREEK_READER_TESSERACT_CMD` or `[ocr] tesseract_cmd`.
`ell` (Modern Greek) is used as a fallback language if `grc` is missing.
