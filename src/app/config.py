"""Environment- and file-driven application settings."""

from __future__ import annotations

import sys
import tomllib
from functools import lru_cache
from pathlib import Path
from typing import Any

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_CONFIG_PATH = PROJECT_ROOT / "config.toml"


def _load_toml(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    with path.open("rb") as handle:
        return tomllib.load(handle)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="GREEK_READER_",
        env_file=".env",
        extra="ignore",
    )

    camera_index: int = 0
    camera_width: int = 1920
    camera_height: int = 1080
    camera_fps: int = 24

    page_roi: list[float] = Field(default_factory=list)

    selection_persist_frames: int = 5
    selection_tolerance_px: int = 24
    selection_padding_px: float = 4.0
    selection_contact_offset_y: float = -12.0

    tesseract_cmd: str = ""
    tesseract_lang: str = "grc"
    tesseract_fallback_lang: str = "ell"
    tesseract_psm: int = 6
    ocr_interval_seconds: float = 8.0
    ocr_page_change_threshold: float = 12.0
    ocr_min_confidence: float = 40.0

    db_path: str = "data/processed/greek.db"

    debug: bool = True
    host: str = "127.0.0.1"
    port: int = 8000
    word_boxes_path: str = "data/processed/demo_word_boxes.json"
    hand_model_path: str = "data/models/hand_landmarker.task"

    @property
    def db_file(self) -> Path:
        path = Path(self.db_path)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return path

    @property
    def word_boxes_file(self) -> Path:
        path = Path(self.word_boxes_path)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return path

    @property
    def hand_model_file(self) -> Path:
        path = Path(self.hand_model_path)
        if not path.is_absolute():
            path = PROJECT_ROOT / path
        return path

    @property
    def roi_tuple(self) -> tuple[float, float, float, float] | None:
        if len(self.page_roi) != 4:
            return None
        x1, y1, x2, y2 = (float(v) for v in self.page_roi)
        if x2 <= x1 or y2 <= y1:
            return None
        return (x1, y1, x2, y2)


def settings_from_toml(path: Path | None = None) -> Settings:
    """Merge config.toml sections into Settings field names."""
    raw = _load_toml(path or DEFAULT_CONFIG_PATH)
    camera = raw.get("camera", {})
    page = raw.get("page", {})
    selection = raw.get("selection", {})
    ocr = raw.get("ocr", {})
    database = raw.get("database", {})
    app = raw.get("app", {})
    mapped = {
        "camera_index": camera.get("index"),
        "camera_width": camera.get("width"),
        "camera_height": camera.get("height"),
        "camera_fps": camera.get("fps"),
        "page_roi": page.get("roi"),
        "selection_persist_frames": selection.get("persist_frames"),
        "selection_tolerance_px": selection.get("tolerance_px"),
        "selection_padding_px": selection.get("padding_px"),
        "selection_contact_offset_y": selection.get("contact_offset_y"),
        "tesseract_cmd": ocr.get("tesseract_cmd"),
        "tesseract_lang": ocr.get("lang"),
        "tesseract_fallback_lang": ocr.get("fallback_lang"),
        "tesseract_psm": ocr.get("psm"),
        "ocr_interval_seconds": ocr.get("interval_seconds"),
        "ocr_page_change_threshold": ocr.get("page_change_threshold"),
        "ocr_min_confidence": ocr.get("min_confidence"),
        "db_path": database.get("path"),
        "debug": app.get("debug"),
        "host": app.get("host"),
        "port": app.get("port"),
        "word_boxes_path": app.get("word_boxes_path"),
        "hand_model_path": app.get("hand_model_path"),
    }
    filtered = {key: value for key, value in mapped.items() if value is not None and value != ""}
    return Settings(**filtered)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return settings_from_toml()


def save_page_roi(roi: list[float], path: Path | None = None) -> None:
    """Persist a calibrated page ROI back to config.toml."""
    config_path = path or DEFAULT_CONFIG_PATH
    raw = _load_toml(config_path)
    raw.setdefault("page", {})
    raw["page"]["roi"] = roi
    _write_toml(config_path, raw)
    get_settings.cache_clear()


def _format_toml_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        escaped = value.replace("\\", "\\\\").replace('"', '\\"')
        return f'"{escaped}"'
    if isinstance(value, list):
        inner = ", ".join(_format_toml_value(item) for item in value)
        return f"[{inner}]"
    return str(value)


def _write_toml(path: Path, data: dict[str, Any]) -> None:
    lines: list[str] = []
    for section, values in data.items():
        if not isinstance(values, dict):
            continue
        lines.append(f"[{section}]")
        for key, value in values.items():
            lines.append(f"{key} = {_format_toml_value(value)}")
        lines.append("")
    path.write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8")


def opencv_backend() -> int:
    import cv2

    if sys.platform == "win32":
        return cv2.CAP_DSHOW
    return cv2.CAP_ANY
