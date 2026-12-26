"""Planar tabletop calibration using four ArUco marker centers.

The mapping is a 2-D projection onto the tabletop plane. Elevated bricks introduce
parallax, so mapped coordinates must be treated as approximate search coordinates.
"""
from __future__ import annotations

import cv2
import numpy as np

# Marker centers in millimetres. Place IDs 0-3 around the work area in this order.
DEFAULT_MARKER_LAYOUT_MM: dict[int, tuple[float, float]] = {
    0: (20.0, 20.0),
    1: (380.0, 20.0),
    2: (380.0, 280.0),
    3: (20.0, 280.0),
}


def _get_aruco_detector():
    if not hasattr(cv2, "aruco"):
        raise RuntimeError("Install opencv-contrib-python to use ArUco calibration")
    aruco = cv2.aruco
    dictionary = aruco.getPredefinedDictionary(aruco.DICT_4X4_50)
    if hasattr(aruco, "ArucoDetector"):
        detector = aruco.ArucoDetector(dictionary, aruco.DetectorParameters())
        return detector.detectMarkers
    parameters = aruco.DetectorParameters_create()
    return lambda image: aruco.detectMarkers(image, dictionary, parameters=parameters)


def estimate_image_to_board_homography(
    frame: np.ndarray,
    marker_layout_mm: dict[int, tuple[float, float]] | None = None,
) -> tuple[np.ndarray | None, list[int]]:
    """Estimate image-pixel -> tabletop-mm homography from visible marker centers.

    Four non-collinear markers are required. Use the generated marker sheets and
    keep their IDs and physical locations consistent with marker_layout_mm.
    """
    layout = marker_layout_mm or DEFAULT_MARKER_LAYOUT_MM
    detect = _get_aruco_detector()
    corners, ids, _ = detect(frame)
    if ids is None:
        return None, []

    image_points: list[list[float]] = []
    board_points: list[list[float]] = []
    used_ids: list[int] = []
    for marker_corners, marker_id_array in zip(corners, ids):
        marker_id = int(marker_id_array[0])
        if marker_id not in layout:
            continue
        center = np.asarray(marker_corners, dtype=np.float32).reshape(4, 2).mean(axis=0)
        image_points.append([float(center[0]), float(center[1])])
        board_points.append([float(layout[marker_id][0]), float(layout[marker_id][1])])
        used_ids.append(marker_id)

    if len(image_points) < 4:
        return None, used_ids
    homography, _ = cv2.findHomography(
        np.asarray(image_points, dtype=np.float32),
        np.asarray(board_points, dtype=np.float32),
        method=cv2.RANSAC,
    )
    return homography, used_ids


def image_point_to_board(
    point_xy: tuple[float, float], homography: np.ndarray
) -> tuple[float, float]:
    """Map one image point to the tabletop coordinate plane in millimetres."""
    point = np.asarray([[[point_xy[0], point_xy[1]]]], dtype=np.float32)
    mapped = cv2.perspectiveTransform(point, homography)[0, 0]
    return float(mapped[0]), float(mapped[1])
