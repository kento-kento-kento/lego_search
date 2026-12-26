import numpy as np
import cv2

from core.segmentation import segment_foreground


def test_segment_foreground_finds_dark_rectangle_on_white_background():
    image = np.full((300, 400, 3), 255, dtype=np.uint8)
    cv2.rectangle(image, (100, 80), (240, 210), (20, 20, 20), thickness=-1)
    mask, boxes = segment_foreground(image, min_area=100)
    assert mask.shape == image.shape[:2]
    assert len(boxes) == 1
    assert boxes[0]["x"] <= 100
    assert boxes[0]["x"] + boxes[0]["w"] >= 240
