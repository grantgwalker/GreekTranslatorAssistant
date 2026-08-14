"""Webcam capture and camera enumeration."""

from __future__ import annotations

import logging
import sys
import time
from dataclasses import dataclass

import cv2
import numpy as np

from app.config import opencv_backend

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class CameraInfo:
    index: int
    width: int
    height: int
    backend: str


def list_cameras(max_index: int = 6) -> list[CameraInfo]:
    """Probe camera indexes. Safe to call when no camera is present."""
    found: list[CameraInfo] = []
    backend = opencv_backend()
    for index in range(max_index):
        cap = cv2.VideoCapture(index, backend)
        try:
            if not cap.isOpened():
                continue
            width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
            found.append(
                CameraInfo(
                    index=index,
                    width=width,
                    height=height,
                    backend="dshow" if backend == getattr(cv2, "CAP_DSHOW", -1) else "default",
                )
            )
        finally:
            cap.release()
    return found


def print_cameras() -> None:
    cameras = list_cameras()
    if not cameras:
        print("No cameras detected.")
        sys.exit(1)
    for camera in cameras:
        print(f"index={camera.index} {camera.width}x{camera.height} ({camera.backend})")


class CameraManager:
    """Owns a VideoCapture and yields BGR frames."""

    def __init__(
        self,
        index: int = 0,
        width: int = 1920,
        height: int = 1080,
        fps: int = 24,
    ) -> None:
        self.index = index
        self.width = width
        self.height = height
        self.fps = fps
        self._cap: cv2.VideoCapture | None = None
        self.connected = False
        self.last_error: str | None = None
        self._last_open_attempt = 0.0

    def open(self) -> bool:
        self.release()
        cap = cv2.VideoCapture(self.index, opencv_backend())
        if not cap.isOpened():
            self.last_error = f"Could not open camera index {self.index}"
            logger.error(self.last_error)
            self.connected = False
            return False
        cap.set(cv2.CAP_PROP_FRAME_WIDTH, self.width)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, self.height)
        cap.set(cv2.CAP_PROP_FPS, self.fps)
        self._cap = cap
        self.connected = True
        self.last_error = None
        actual_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or self.width)
        actual_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or self.height)
        logger.info("Camera %s opened at %sx%s", self.index, actual_w, actual_h)
        return True

    def read(self) -> np.ndarray | None:
        if self._cap is None or not self._cap.isOpened():
            self.connected = False
            self._maybe_reconnect()
            return None
        ok, frame = self._cap.read()
        if not ok or frame is None:
            self.connected = False
            self.last_error = "Camera disconnected or failed to read a frame"
            logger.warning(self.last_error)
            self.release()
            return None
        self.connected = True
        self.last_error = None
        return frame

    def _maybe_reconnect(self) -> None:
        now = time.monotonic()
        if now - self._last_open_attempt < 2.0:
            return
        self._last_open_attempt = now
        logger.info("Attempting to reopen camera %s", self.index)
        self.open()

    def release(self) -> None:
        if self._cap is not None:
            self._cap.release()
            self._cap = None
        self.connected = False
