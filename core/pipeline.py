"""Frame processing pipeline: foreground segmentation plus temporal region IDs."""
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
    return {
        "type": "result",
        "frame_id": frame_id,
        "status": "tracking_preview",
        "image_width": int(frame.shape[1]),
        "image_height": int(frame.shape[0]),
        "regions": regions,
        "mask_nonzero_ratio": float(np.count_nonzero(mask) / mask.size),
        "message": "領域追跡プレビュー中（部品種類の認識・遮蔽後の位置推定は未実装）",
    }
