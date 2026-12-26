"""Baseline foreground segmentation for a controlled, contrasting tabletop."""
from __future__ import annotations

import cv2
import numpy as np


def segment_foreground(
    frame: np.ndarray,
    min_area: int = 300,
    blur_size: int = 5,
) -> tuple[np.ndarray, list[dict[str, int]]]:
    """Return an Otsu foreground mask and external-component bounding boxes.

    This is an initial baseline, not a robust LEGO instance segmentation method.
    White/light parts on a white background and touching parts can be missed or merged.
    """
    if frame is None or frame.size == 0:
        raise ValueError("frame must be a non-empty image")
    if blur_size < 1 or blur_size % 2 == 0:
        raise ValueError("blur_size must be a positive odd integer")

    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (blur_size, blur_size), 0)
    _, mask = cv2.threshold(
        blurred, 0, 255, cv2.THRESH_BINARY_INV | cv2.THRESH_OTSU
    )
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    boxes: list[dict[str, int]] = []
    for contour in contours:
        area = int(cv2.contourArea(contour))
        if area < min_area:
            continue
        x, y, width, height = cv2.boundingRect(contour)
        boxes.append({"x": int(x), "y": int(y), "w": int(width), "h": int(height), "area": area})
    boxes.sort(key=lambda box: box["area"], reverse=True)
    return mask, boxes
