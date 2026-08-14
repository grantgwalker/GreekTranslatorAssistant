"""Tests that do not require a live webcam."""

from app.camera.manager import list_cameras
from app.config import Settings, settings_from_toml


def test_list_cameras_returns_list() -> None:
    cameras = list_cameras(max_index=0)
    assert cameras == []


def test_settings_load_from_toml(tmp_path) -> None:
    path = tmp_path / "config.toml"
    path.write_text(
        """
[camera]
index = 2
width = 1280
height = 720
fps = 15

[app]
debug = false
host = "127.0.0.1"
port = 9000
""".strip()
        + "\n",
        encoding="utf-8",
    )
    settings = settings_from_toml(path)
    assert settings.camera_index == 2
    assert settings.camera_width == 1280
    assert settings.debug is False
    assert settings.port == 9000


def test_default_settings() -> None:
    settings = Settings()
    assert settings.camera_index == 0
    assert settings.tesseract_lang == "grc"
