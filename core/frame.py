"""Image decoding and basic frame validation."""
from __future__ import annotations

import cv2
import numpy as np


def decode_jpeg(payload: bytes) -> np.ndarray:
    """Decode a JPEG/PNG byte payload into a BGR image; raise ValueError on failure."""
    if not payload:
        raise ValueError("Empty image payload")
    encoded = np.frombuffer(payload, dtype=np.uint8)
    frame = cv2.imdecode(encoded, cv2.IMREAD_COLOR)
    if frame is None or frame.size == 0:
        raise ValueError("Could not decode image payload")
    return frame
