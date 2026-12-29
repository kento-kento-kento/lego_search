"""FastAPI application serving the phone UI and a WebSocket frame channel."""
from __future__ import annotations

import hmac
import json
import logging
from pathlib import Path

import cv2
from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from core.frame import decode_jpeg
from core.pipeline import process_frame
from core.region_tracker import RegionTracker
from recognition.brickognize import BrickognizeClient
from recognition.target_recognition import recognize_target_in_regions
from server.config import settings

ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT / "web"
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("lego-temporal-search")

app = FastAPI(title="LEGO Temporal Search Prototype", version="0.3.0")
app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


@app.get("/")
async def index():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/health")
async def health():
    return JSONResponse({"status": "ok", "pipeline": "foreground-segmentation-region-tracking-and-target-recognition"})


@app.websocket("/ws")
async def websocket_frames(websocket: WebSocket):
    token = websocket.query_params.get("token", "")
    expected = settings.access_token
    if expected and not hmac.compare_digest(token, expected):
        await websocket.close(code=1008, reason="Invalid access token")
        return
    if not expected:
        logger.warning("APP_ACCESS_TOKEN is empty. WebSocket is unauthenticated.")

    await websocket.accept()
    pending_meta: dict = {}
    tracker = RegionTracker()
    brickognize = BrickognizeClient(base_url=settings.brickognize_base_url)
    latest_frame = None
    latest_result: dict | None = None
    target: dict | None = None
    try:
        while True:
            message = await websocket.receive()
            if message.get("type") == "websocket.disconnect":
                break
            if message.get("text") is not None:
                try:
                    payload = json.loads(message["text"])
                except json.JSONDecodeError:
                    await websocket.send_json({"type": "error", "message": "Invalid JSON metadata"})
                    continue

                if payload.get("type") == "frame_meta":
                    pending_meta = payload
                elif payload.get("type") == "ping":
                    await websocket.send_json({"type": "pong"})
                elif payload.get("type") == "identify_target":
                    if latest_frame is None or latest_result is None:
                        await websocket.send_json({
                            "type": "target_recognition", "found": False,
                            "message": "カメラ画像を受信してから認識を実行してください。",
                        })
                        continue
                    requested_id = str(payload.get("target_part_id") or settings.target_part_id).strip()
                    try:
                        recognition = await recognize_target_in_regions(
                            latest_frame, latest_result.get("regions", []), requested_id,
                            brickognize, min_similarity=settings.brickognize_min_similarity,
                        )
                    except Exception as exc:
                        logger.exception("Target recognition failed")
                        await websocket.send_json({
                            "type": "target_recognition", "found": False,
                            "message": f"認識処理に失敗しました: {exc}",
                        })
                        continue
                    if recognition.get("found"):
                        target = {
                            "part_id": recognition["target_part_id"],
                            "name": recognition.get("target_name", ""),
                            "score": recognition["score"],
                            "track_id": recognition["track_id"],
                            "bbox": recognition["bbox"],
                            "status": "visible",
                        }
                        await websocket.send_json({
                            "type": "target_recognition", "found": True,
                            "target": target,
                            "attempted_regions": recognition.get("attempted_regions", 0),
                            "candidates": recognition.get("candidates", []),
                            "message": f"対象部品 {target['part_id']} を認識しました（ID {target['track_id']}）。",
                        })
                    else:
                        target = None
                        await websocket.send_json({
                            "type": "target_recognition", "found": False,
                            "attempted_regions": recognition.get("attempted_regions", 0),
                            "candidates": recognition.get("candidates", []),
                            "errors": recognition.get("errors", []),
                            "message": f"対象部品 {requested_id} は見つかりませんでした。部品を離して置き、再試行してください。",
                        })
                else:
                    await websocket.send_json({"type": "info", "message": "Unknown message type"})

            elif message.get("bytes") is not None:
                try:
                    frame = decode_jpeg(message["bytes"])
                    frame_id = int(pending_meta.get("frame_id", -1))
                    result = process_frame(frame, frame_id, tracker)
                    latest_frame = frame.copy()
                    latest_result = result
                    result["client_timestamp_ms"] = pending_meta.get("timestamp_ms")
                    result["target_part_id_requested"] = pending_meta.get("target_part_id")

                    if target is not None:
                        target_id = int(target["track_id"])
                        visible_region = next((r for r in result["regions"]
                                               if r.get("track_id") == target_id), None)
                        merged_region = next((r for r in result["regions"]
                                              if target_id in r.get("track_ids", [])
                                              and r.get("tracking_status") == "merged"), None)
                        prediction = next((p for p in result["predictions"]
                                           if int(p.get("track_id", -1)) == target_id), None)
                        if visible_region is not None:
                            target["status"] = "visible"
                            target["bbox"] = {k: int(visible_region[k]) for k in ("x", "y", "w", "h")}
                            target["prediction"] = None
                        elif merged_region is not None:
                            target["status"] = "merged_region"
                            target["prediction"] = prediction
                        elif prediction is not None:
                            target["status"] = "temporarily_missing"
                            target["prediction"] = prediction
                        else:
                            target["status"] = "not_tracked"
                            target["prediction"] = None
                        result["target"] = target
                    else:
                        result["target"] = None
                    await websocket.send_json(result)
                except (ValueError, cv2.error) as exc:
                    await websocket.send_json({"type": "error", "message": str(exc)})
    except WebSocketDisconnect:
        logger.info("Phone client disconnected")
