"""Temporal association for foreground regions, including temporary merges.

This is a lightweight image-space tracker. It preserves IDs through a merged
foreground component when the previous track centers remain inside that
component. It is not a LEGO instance recognizer and cannot infer unobserved
motion while parts are fully occluded.
"""
from __future__ import annotations

from dataclasses import dataclass
from math import hypot
from typing import Any


@dataclass
class _Track:
    track_id: int
    bbox: tuple[int, int, int, int]
    last_seen_frame: int
    status: str = "visible"
    missed_frames: int = 0


def _center(box: dict[str, int] | tuple[int, int, int, int]) -> tuple[float, float]:
    if isinstance(box, dict):
        x, y, w, h = box["x"], box["y"], box["w"], box["h"]
    else:
        x, y, w, h = box
    return x + w / 2.0, y + h / 2.0


def _as_tuple(box: dict[str, int]) -> tuple[int, int, int, int]:
    return int(box["x"]), int(box["y"]), int(box["w"]), int(box["h"])


def _contains_center(detection: dict[str, int], track_box: tuple[int, int, int, int]) -> bool:
    cx, cy = _center(track_box)
    x, y, w, h = (detection[k] for k in ("x", "y", "w", "h"))
    # A small margin tolerates segmentation jitter at the component boundary.
    margin = 4
    return x - margin <= cx <= x + w + margin and y - margin <= cy <= y + h + margin


def _iou(a: tuple[int, int, int, int], b: dict[str, int]) -> float:
    ax, ay, aw, ah = a
    bx, by, bw, bh = (b[k] for k in ("x", "y", "w", "h"))
    left, top = max(ax, bx), max(ay, by)
    right, bottom = min(ax + aw, bx + bw), min(ay + ah, by + bh)
    intersection = max(0, right - left) * max(0, bottom - top)
    union = aw * ah + bw * bh - intersection
    return intersection / union if union > 0 else 0.0


class RegionTracker:
    """Assign persistent IDs to detections and retain IDs during region merges."""

    def __init__(self, max_missed_frames: int = 15, max_center_distance: float = 85.0):
        self.max_missed_frames = int(max_missed_frames)
        self.max_center_distance = float(max_center_distance)
        self._tracks: dict[int, _Track] = {}
        self._next_id = 1
        self._last_frame_id: int | None = None

    def reset(self) -> None:
        self._tracks.clear()
        self._next_id = 1
        self._last_frame_id = None

    def update(self, detections: list[dict[str, int]], frame_id: int) -> list[dict[str, Any]]:
        frame_number = int(frame_id)
        if self._last_frame_id is not None and frame_number <= self._last_frame_id:
            # Keep aging deterministic if a client restarts its frame counter.
            frame_number = self._last_frame_id + 1
        self._last_frame_id = frame_number

        active = {
            tid: track for tid, track in self._tracks.items()
            if frame_number - track.last_seen_frame <= self.max_missed_frames
        }
        for tid in list(self._tracks):
            if tid not in active:
                del self._tracks[tid]

        results: list[dict[str, Any] | None] = [None] * len(detections)
        used_tracks: set[int] = set()
        merged_detection_indices: set[int] = set()

        # First detect a single foreground component that contains the last
        # observed centers of two or more previously separate tracks.
        for index, detection in enumerate(detections):
            contained = [
                tid for tid, track in active.items()
                if tid not in used_tracks and _contains_center(detection, track.bbox)
            ]
            if len(contained) >= 2:
                ids = sorted(contained)
                for tid in ids:
                    track = active[tid]
                    track.status = "merged"
                    track.last_seen_frame = frame_number
                    track.missed_frames = 0
                    used_tracks.add(tid)
                results[index] = {
                    **detection,
                    "track_id": None,
                    "track_ids": ids,
                    "tracking_status": "merged",
                }
                merged_detection_indices.add(index)

        # Match remaining detections to remaining tracks using IoU and center
        # distance. Greedy one-to-one matching is sufficient for this MVP.
        candidates: list[tuple[float, int, int]] = []
        for index, detection in enumerate(detections):
            if index in merged_detection_indices:
                continue
            dcx, dcy = _center(detection)
            for tid, track in active.items():
                if tid in used_tracks:
                    continue
                tcx, tcy = _center(track.bbox)
                distance = hypot(dcx - tcx, dcy - tcy)
                overlap = _iou(track.bbox, detection)
                if distance <= self.max_center_distance or overlap >= 0.05:
                    # Lower score is better; overlap helps when centers shift.
                    score = distance / max(1.0, self.max_center_distance) + (1.0 - overlap)
                    candidates.append((score, index, tid))

        matched_detections: set[int] = set()
        for _, index, tid in sorted(candidates):
            if index in matched_detections or tid in used_tracks:
                continue
            detection = detections[index]
            track = active[tid]
            track.bbox = _as_tuple(detection)
            track.last_seen_frame = frame_number
            track.status = "visible"
            track.missed_frames = 0
            used_tracks.add(tid)
            matched_detections.add(index)
            results[index] = {
                **detection,
                "track_id": tid,
                "track_ids": [tid],
                "tracking_status": "visible",
            }

        # Unmatched detections begin new tracks.
        for index, detection in enumerate(detections):
            if results[index] is not None:
                continue
            tid = self._next_id
            self._next_id += 1
            self._tracks[tid] = _Track(
                track_id=tid,
                bbox=_as_tuple(detection),
                last_seen_frame=frame_number,
            )
            results[index] = {
                **detection,
                "track_id": tid,
                "track_ids": [tid],
                "tracking_status": "new",
            }

        # Age tracks that were neither visible nor part of a detected merge.
        for tid, track in active.items():
            if tid not in used_tracks:
                track.missed_frames = frame_number - track.last_seen_frame
                track.status = "temporarily_missing"

        return [item for item in results if item is not None]

    def debug_tracks(self) -> list[dict[str, Any]]:
        """Return track state for tests/debugging; not sent to the browser."""
        return [
            {
                "track_id": track.track_id,
                "bbox": track.bbox,
                "status": track.status,
                "missed_frames": track.missed_frames,
            }
            for track in sorted(self._tracks.values(), key=lambda item: item.track_id)
        ]
