"""Generate the four ArUco marker PNGs used by the tabletop calibration."""
from __future__ import annotations

from pathlib import Path
import cv2


def main() -> None:
    if not hasattr(cv2, "aruco"):
        raise SystemExit("opencv-contrib-python is required")
    output = Path(__file__).resolve().parents[1] / "data" / "markers"
    output.mkdir(parents=True, exist_ok=True)
    aruco = cv2.aruco
    dictionary = aruco.getPredefinedDictionary(aruco.DICT_4X4_50)
    for marker_id in range(4):
        if hasattr(aruco, "generateImageMarker"):
            image = aruco.generateImageMarker(dictionary, marker_id, 600)
        else:
            image = aruco.drawMarker(dictionary, marker_id, 600)
        cv2.imwrite(str(output / f"aruco_{marker_id}.png"), image)
    print(f"Created markers in: {output}")
    print("Print at identical physical size; place IDs 0-3 at the four work-area corners.")


if __name__ == "__main__":
    main()
