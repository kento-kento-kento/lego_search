"""Sparse Lucas-Kanade optical-flow tracker for one visible target crop."""
from __future__ import annotations

import cv2
import numpy as np


class OpticalFlowBoxTracker:
    """Track a rectangle while enough internal feature points remain visible.

    This module does not identify LEGO parts. Initialize it only after a crop has
    been classified as the selected target part type.
    """

    def __init__(self, frame: np.ndarray, bbox: tuple[int, int, int, int]):
        self.previous_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        self.bbox = tuple(int(value) for value in bbox)
        self.points = self._features(self.previous_gray, self.bbox)

    @staticmethod
    def _features(gray: np.ndarray, bbox: tuple[int, int, int, int]):
        x, y, width, height = bbox
        roi_mask = np.zeros_like(gray)
        x2 = max(x + 1, min(gray.shape[1], x + width))
        y2 = max(y + 1, min(gray.shape[0], y + height))
        roi_mask[max(0, y):y2, max(0, x):x2] = 255
        return cv2.goodFeaturesToTrack(
            gray,
            maxCorners=60,
            qualityLevel=0.01,
            minDistance=4,
            mask=roi_mask,
            blockSize=5,
        )

    def update(self, frame: np.ndarray) -> tuple[tuple[int, int, int, int] | None, int]:
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        if self.points is None or len(self.points) < 4:
            self.previous_gray = gray
            self.points = self._features(gray, self.bbox)
            return None, 0

        next_points, status, errors = cv2.calcOpticalFlowPyrLK(
            self.previous_gray,
            gray,
            self.points,
            None,
            winSize=(21, 21),
            maxLevel=3,
            criteria=(cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 30, 0.01),
        )
        if next_points is None or status is None:
            self.previous_gray = gray
            return None, 0

        good_old = self.points[status.reshape(-1) == 1].reshape(-1, 2)
        good_new = next_points[status.reshape(-1) == 1].reshape(-1, 2)
        if len(good_new) < 4:
            self.previous_gray = gray
            self.points = None
            return None, int(len(good_new))

        transform, inliers = cv2.estimateAffinePartial2D(
            good_old, good_new, method=cv2.RANSAC, ransacReprojThreshold=3.0
        )
        if transform is None:
            self.previous_gray = gray
            self.points = None
            return None, int(len(good_new))

        x, y, width, height = self.bbox
        corners = np.array(
            [[x, y], [x + width, y], [x + width, y + height], [x, y + height]],
            dtype=np.float32,
        )
        moved = cv2.transform(corners[None, :, :], transform)[0]
        x_min, y_min = np.floor(moved.min(axis=0)).astype(int)
        x_max, y_max = np.ceil(moved.max(axis=0)).astype(int)
        x_min = max(0, x_min)
        y_min = max(0, y_min)
        x_max = min(gray.shape[1], x_max)
        y_max = min(gray.shape[0], y_max)
        self.bbox = (x_min, y_min, max(1, x_max - x_min), max(1, y_max - y_min))
        self.previous_gray = gray
        self.points = self._features(gray, self.bbox)
        return self.bbox, int(len(good_new))
