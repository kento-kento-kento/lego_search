"""Asynchronous client for Brickognize's single-item part-recognition endpoint."""
from __future__ import annotations

import httpx


class BrickognizeClient:
    def __init__(
        self,
        base_url: str = "https://api.brickognize.com",
        timeout_seconds: float = 20.0,
    ):
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds

    async def identify_part_crop(
        self,
        image_bytes: bytes,
        filename: str = "part.jpg",
        top_k_items: int = 5,
        min_similarity_items: float = 0.55,
    ) -> dict:
        """Identify one cropped part image. Do not pass a full multi-part scene.

        The API documentation allows repeating query_image for multiple views of
        the same item; it does not describe persistent tracking across video frames.
        """
        if not image_bytes:
            raise ValueError("image_bytes must not be empty")
        url = f"{self.base_url}/predict/parts/"
        files = {"query_image": (filename, image_bytes, "image/jpeg")}
        params = {
            "top_k_items": top_k_items,
            "min_similarity_items": min_similarity_items,
        }
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.post(url, params=params, files=files)
            response.raise_for_status()
            return response.json()
