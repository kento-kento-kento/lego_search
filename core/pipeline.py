"""Current frame-processing pipeline (diagnostic MVP).

The MVP currently performs image segmentation and returns image-space boxes.
Recognition, multi-object association, table-coordinate tracking and zone ranking
are intentionally modular and are added in later commits.
"""
from __future__ import annotations

import cv2
import numpy as np

from core.segmentation import segment_foreground


def process_frame(frame: np.ndarray, frame_id: int) -> dict:
    mask, boxes = segment_foreground(frame)
    display = frame.copy()
    for index, box in enumerate(boxes):
        x, y, width, height = box["x"], box["y"], box["w"], box["h"]
        cv2.rectangle(display, (x, y), (x + width, y + height), (0, 180, 255), 2)
        cv2.putText(
            display,
            f"region {index + 1}",
            (x, max(18, y - 6)),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (0, 180, 255),
            1,
            cv2.LINE_AA,
        )
    return {
        "type": "result",
        "frame_id": frame_id,
        "status": "segmentation_preview_only",
        "image_width": int(frame.shape[1]),
        "image_height": int(frame.shape[0]),
        "regions": boxes,
        "mask_nonzero_ratio": float(np.count_nonzero(mask) / mask.size),
        "message": "This preview does not yet identify or track target LEGO parts.",
    }
