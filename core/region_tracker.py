"""Temporal association for foreground regions and occlusion search predictions.

Predictions are image-space hypotheses only. A merged foreground component does
not prove that every tracked object is fully hidden.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from math import exp, hypot
from typing import Any


@dataclass
class _Track:
    track_id: int
    bbox: tuple[int, int, int, int]
    last_seen_frame: int
    last_visible_frame: int
    previous_visible_center: tuple[float, float] | None = None
    velocity: tuple[float, float] = (0.0, 0.0)  # pixels per frame
    status: str = "visible"
    missed_frames: int = 0
    history: list[tuple[int, float, float]] = field(default_factory=list)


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
    """Assign persistent IDs and produce uncertainty-aware image-space predictions."""

    def __init__(
        self,
        max_missed_frames: int = 15,
        max_center_distance: float = 85.0,
        uncertainty_growth_px_per_frame: float = 3.0,
        base_uncertainty_px: float = 6.0,
    ):
        self.max_missed_frames = int(max_missed_frames)
        self.max_center_distance = float(max_center_distance)
        self.uncertainty_growth_px_per_frame = float(uncertainty_growth_px_per_frame)
        self.base_uncertainty_px = float(base_uncertainty_px)
        self._tracks: dict[int, _Track] = {}
        self._next_id = 1
        self._last_frame_id: int | None = None

    def reset(self) -> None:
        self._tracks.clear()
        self._next_id = 1
        self._last_frame_id = None

    def _update_motion(self, track: _Track, new_bbox: dict[str, int], frame_number: int) -> None:
        new_center = _center(new_bbox)
        old_center = _center(track.bbox)
        dt = max(1, frame_number - track.last_visible_frame)
        measured_velocity = (
            (new_center[0] - old_center[0]) / dt,
            (new_center[1] - old_center[1]) / dt,
        )
        # Smooth noisy frame-to-frame motion while retaining the first estimate.
        track.velocity = (
            0.5 * track.velocity[0] + 0.5 * measured_velocity[0],
            0.5 * track.velocity[1] + 0.5 * measured_velocity[1],
        )
        track.previous_visible_center = old_center
        track.history.append((frame_number, new_center[0], new_center[1]))
        track.history = track.history[-12:]
        track.bbox = _as_tuple(new_bbox)
        track.last_visible_frame = frame_number
        track.last_seen_frame = frame_number
        track.status = "visible"
        track.missed_frames = 0

    def _prediction(self, track: _Track, frame_number: int) -> dict[str, Any]:
        elapsed = max(1, frame_number - track.last_visible_frame)
        x, y, width, height = track.bbox
        cx, cy = _center(track.bbox)
        predicted_cx = cx + track.velocity[0] * elapsed
        predicted_cy = cy + track.velocity[1] * elapsed
        uncertainty = self.base_uncertainty_px + self.uncertainty_growth_px_per_frame * elapsed
        predicted_bbox = {
            "x": int(round(predicted_cx - width / 2)),
            "y": int(round(predicted_cy - height / 2)),
            "w": width,
            "h": height,
        }
        search_bbox = {
            "x": int(round(predicted_bbox["x"] - uncertainty)),
            "y": int(round(predicted_bbox["y"] - uncertainty)),
            "w": int(round(width + 2 * uncertainty)),
            "h": int(round(height + 2 * uncertainty)),
        }
        confidence = float(exp(-elapsed / 8.0))
        return {
            "track_id": track.track_id,
            "status": "merged_region" if track.status == "merged" else "temporarily_missing",
            "last_visible_frame": track.last_visible_frame,
            "elapsed_frames": elapsed,
            "predicted_bbox": predicted_bbox,
            "search_bbox": search_bbox,
            "uncertainty_px": round(uncertainty, 2),
            "confidence": round(confidence, 4),
            "velocity_px_per_frame": {
                "x": round(track.velocity[0], 3),
                "y": round(track.velocity[1], 3),
            },
        }

    def update(self, detections: list[dict[str, int]], frame_id: int) -> list[dict[str, Any]]:
        frame_number = int(frame_id)
        if self._last_frame_id is not None and frame_number <= self._last_frame_id:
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
                    track.missed_frames = frame_number - track.last_visible_frame
                    used_tracks.add(tid)
                results[index] = {
                    **detection,
                    "track_id": None,
                    "track_ids": ids,
                    "tracking_status": "merged",
                }
                merged_detection_indices.add(index)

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
                    score = distance / max(1.0, self.max_center_distance) + (1.0 - overlap)
                    candidates.append((score, index, tid))

        matched_detections: set[int] = set()
        for _, index, tid in sorted(candidates):
            if index in matched_detections or tid in used_tracks:
                continue
            detection = detections[index]
            track = active[tid]
            self._update_motion(track, detection, frame_number)
            used_tracks.add(tid)
            matched_detections.add(index)
            results[index] = {
                **detection,
                "track_id": tid,
                "track_ids": [tid],
                "tracking_status": "visible",
            }

        for index, detection in enumerate(detections):
            if results[index] is not None:
                continue
            tid = self._next_id
            self._next_id += 1
            center = _center(detection)
            self._tracks[tid] = _Track(
                track_id=tid,
                bbox=_as_tuple(detection),
                last_seen_frame=frame_number,
                last_visible_frame=frame_number,
                history=[(frame_number, center[0], center[1])],
            )
            results[index] = {
                **detection,
                "track_id": tid,
                "track_ids": [tid],
                "tracking_status": "new",
            }

        for tid, track in active.items():
            if tid not in used_tracks:
                track.missed_frames = frame_number - track.last_visible_frame
                if track.status != "merged":
                    track.status = "temporarily_missing"

        return [item for item in results if item is not None]

    def get_predictions(self, frame_id: int) -> list[dict[str, Any]]:
        """Return image-space search hypotheses for merged or temporarily missing tracks."""
        frame_number = int(frame_id)
        predictions = []
        for track in sorted(self._tracks.values(), key=lambda item: item.track_id):
            if track.status not in {"merged", "temporarily_missing"}:
                continue
            elapsed = frame_number - track.last_visible_frame
            if elapsed < 1 or elapsed > self.max_missed_frames:
                continue
            predictions.append(self._prediction(track, frame_number))
        return predictions

    def debug_tracks(self) -> list[dict[str, Any]]:
        return [
            {
                "track_id": track.track_id,
                "bbox": track.bbox,
                "status": track.status,
                "missed_frames": track.missed_frames,
                "velocity": track.velocity,
                "last_visible_frame": track.last_visible_frame,
            }
            for track in sorted(self._tracks.values(), key=lambda item: item.track_id)
        ]
