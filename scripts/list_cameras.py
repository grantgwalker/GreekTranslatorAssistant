"""Print detected webcams."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from app.camera.manager import print_cameras  # noqa: E402

if __name__ == "__main__":
    print_cameras()
