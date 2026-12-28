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
from server.config import settings

ROOT = Path(__file__).resolve().parents[1]
WEB_DIR = ROOT / "web"
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("lego-temporal-search")

app = FastAPI(title="LEGO Temporal Search Prototype", version="0.2.0")
app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")


@app.get("/")
async def index():
    return FileResponse(WEB_DIR / "index.html")


@app.get("/health")
async def health():
    return JSONResponse({"status": "ok", "pipeline": "foreground-segmentation-and-region-tracking"})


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
    # A separate tracker per connection prevents IDs leaking between clients.
    tracker = RegionTracker()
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
                else:
                    await websocket.send_json({"type": "info", "message": "Unknown message type"})
            elif message.get("bytes") is not None:
                try:
                    frame = decode_jpeg(message["bytes"])
                    frame_id = int(pending_meta.get("frame_id", -1))
                    result = process_frame(frame, frame_id, tracker)
                    result["client_timestamp_ms"] = pending_meta.get("timestamp_ms")
                    result["target_part_id_requested"] = pending_meta.get("target_part_id")
                    await websocket.send_json(result)
                except (ValueError, cv2.error) as exc:
                    await websocket.send_json({"type": "error", "message": str(exc)})
    except WebSocketDisconnect:
        logger.info("Phone client disconnected")
