"""Frame processing pipeline: foreground segmentation plus temporal predictions."""
from __future__ import annotations

import numpy as np

from core.region_tracker import RegionTracker
from core.segmentation import segment_foreground


def process_frame(
    frame: np.ndarray,
    frame_id: int,
    tracker: RegionTracker | None = None,
) -> dict:
    mask, boxes = segment_foreground(frame)
    regions = tracker.update(boxes, frame_id) if tracker is not None else boxes
    predictions = tracker.get_predictions(frame_id) if tracker is not None else []
    return {
        "type": "result",
        "frame_id": frame_id,
        "status": "tracking_with_occlusion_hypotheses",
        "image_width": int(frame.shape[1]),
        "image_height": int(frame.shape[0]),
        "regions": regions,
        "predictions": predictions,
        "mask_nonzero_ratio": float(np.count_nonzero(mask) / mask.size),
        "message": (
            "領域追跡中。破線は遮蔽・未検出領域の探索仮説です。"
            "完全遮蔽や実際の位置を確定するものではありません。"
        ),
    }
