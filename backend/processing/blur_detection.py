"""OpenCV-based image blur detection for FIELDWISE AI.

Uses the Laplacian variance method: a sharp image has high variance;
a blurred image has low variance. The threshold is configurable via
the BLUR_THRESHOLD environment variable (default 100.0).
"""
from __future__ import annotations

import logging
from typing import Optional

import cv2
import numpy as np

from backend.config import get_settings

logger = logging.getLogger(__name__)

DEFAULT_BLUR_THRESHOLD = 100.0


def detect_blur(
    image_bytes: bytes,
    threshold: Optional[float] = None,
) -> dict:
    """Detect whether an image is blurred using the Laplacian variance method.

    Args:
        image_bytes: Raw image bytes (JPEG, PNG, or WEBP).
        threshold: Override for the blur threshold.  Defaults to
                   ``Settings.BLUR_THRESHOLD`` (default 100.0).

    Returns:
        dict with keys:
            quality_status: "ACCEPTABLE" or "BLURRED"
            laplacian_variance: float — variance of the Laplacian transform
    """
    effective_threshold = (
        threshold if threshold is not None else float(get_settings().BLUR_THRESHOLD)
    )

    nparr = np.frombuffer(image_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    if img is None:
        logger.warning("cv2.imdecode returned None — treating image as BLURRED")
        return {"quality_status": "BLURRED", "laplacian_variance": 0.0}

    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    variance = float(cv2.Laplacian(gray, cv2.CV_64F).var())

    quality_status = "ACCEPTABLE" if variance >= effective_threshold else "BLURRED"
    logger.debug(
        "Blur detection: variance=%.4f threshold=%.4f status=%s",
        variance,
        effective_threshold,
        quality_status,
    )

    return {
        "quality_status": quality_status,
        "laplacian_variance": round(variance, 4),
    }
