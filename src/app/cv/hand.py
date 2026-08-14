"""MediaPipe index-fingertip tracking."""

from __future__ import annotations

import logging
import urllib.request
from pathlib import Path

import cv2
import numpy as np

from app.models.domain import HandState

logger = logging.getLogger(__name__)

HAND_LANDMARKER_URL = (
    "https://storage.googleapis.com/mediapipe-models/hand_landmarker/"
    "hand_landmarker/float16/1/hand_landmarker.task"
)
INDEX_FINGER_TIP = 8


def ensure_hand_model(path: Path) -> Path:
    if path.is_file() and path.stat().st_size > 1000:
        return path
    path.parent.mkdir(parents=True, exist_ok=True)
    logger.info("Downloading MediaPipe hand landmarker to %s", path)
    urllib.request.urlretrieve(HAND_LANDMARKER_URL, path)
    return path


class HandTracker:
    """Tracks one hand and reports the index fingertip in pixel coordinates."""

    def __init__(self, model_path: Path, num_hands: int = 1) -> None:
        self.model_path = ensure_hand_model(model_path)
        self._landmarker = None
        self._timestamp_ms = 0
        self._init_landmarker(num_hands)

    def _init_landmarker(self, num_hands: int) -> None:
        from mediapipe.tasks import python
        from mediapipe.tasks.python import vision

        options = vision.HandLandmarkerOptions(
            base_options=python.BaseOptions(model_asset_path=str(self.model_path)),
            running_mode=vision.RunningMode.VIDEO,
            num_hands=num_hands,
            min_hand_detection_confidence=0.5,
            min_hand_presence_confidence=0.5,
            min_tracking_confidence=0.5,
        )
        self._landmarker = vision.HandLandmarker.create_from_options(options)
        self._timestamp_ms = 0

    def process(self, frame_bgr: np.ndarray) -> HandState:
        import mediapipe as mp

        if self._landmarker is None:
            return HandState(detected=False)
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
        self._timestamp_ms += 33
        result = self._landmarker.detect_for_video(mp_image, self._timestamp_ms)
        if not result.hand_landmarks:
            return HandState(detected=False)

        landmarks = result.hand_landmarks[0]
        tip = landmarks[INDEX_FINGER_TIP]
        height, width = frame_bgr.shape[:2]
        score = 1.0
        if result.handedness:
            cats = result.handedness[0]
            if cats:
                score = float(cats[0].score)
        return HandState(
            detected=True,
            confidence=score,
            index_tip_x=float(tip.x * width),
            index_tip_y=float(tip.y * height),
        )

    def close(self) -> None:
        if self._landmarker is not None:
            self._landmarker.close()
            self._landmarker = None
