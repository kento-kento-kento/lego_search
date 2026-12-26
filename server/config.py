"""Environment-backed application settings."""
from __future__ import annotations

import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class Settings:
    access_token: str = os.getenv("APP_ACCESS_TOKEN", "")
    host: str = os.getenv("HOST", "0.0.0.0")
    port: int = int(os.getenv("PORT", "8000"))
    frame_sample_interval_ms: int = int(os.getenv("FRAME_SAMPLE_INTERVAL_MS", "250"))
    brickognize_base_url: str = os.getenv("BRICKOGNIZE_BASE_URL", "https://api.brickognize.com")
    brickognize_min_similarity: float = float(os.getenv("BRICKOGNIZE_MIN_SIMILARITY", "0.55"))
    target_part_id: str = os.getenv("TARGET_PART_ID", "3039")
    target_color_id: str = os.getenv("TARGET_COLOR_ID", "")


settings = Settings()
