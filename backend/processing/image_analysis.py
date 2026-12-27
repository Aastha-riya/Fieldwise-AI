"""Image pre-processing utilities for FIELDWISE AI.

Provides thumbnail generation, image persistence, and file validation.
"""
from __future__ import annotations

import io
import logging
import os
import re
from pathlib import Path
from typing import Optional

from PIL import Image

logger = logging.getLogger(__name__)

# Allowed MIME types and extensions for image uploads
ALLOWED_IMAGE_MIME_TYPES = {"image/jpeg", "image/png", "image/webp"}
ALLOWED_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}


def _sanitize_filename(original_filename: str, fallback: str = "upload") -> str:
    """Return a safe single-segment filename containing only safe ASCII chars."""
    name = Path(original_filename or fallback).name.replace(" ", "_")
    name = re.sub(r"[^A-Za-z0-9._-]", "_", name)
    name = name.lstrip(".") or fallback
    return name[:120]


def _resolve_within_base(base_dir: Path, target_path: Path) -> Path:
    """Ensure target_path resolves strictly inside base_dir (prevents traversal)."""
    base_resolved = base_dir.resolve()
    target_resolved = target_path.resolve()
    if base_resolved not in target_resolved.parents and target_resolved != base_resolved:
        raise ValueError("Resolved upload path escapes UPLOAD_BASE_DIR")
    return target_resolved


def _matches_image_magic(data: bytes) -> bool:
    """Check leading magic bytes for JPEG, PNG, or WEBP."""
    if len(data) < 12:
        return False
    if data[:3] == b"\xff\xd8\xff":
        return True
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return True
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return True
    return False


class FileValidationError(Exception):
    """Raised when an uploaded file fails validation checks."""

    def __init__(self, message: str, constraint: str = "") -> None:
        super().__init__(message)
        self.constraint = constraint


def validate_image_file(
    content_type: str,
    filename: str,
    size_bytes: int,
    max_mb: int = 20,
    file_bytes: Optional[bytes] = None,
) -> None:
    """Validate an image file upload.

    Raises:
        FileValidationError: when MIME type, extension, size, or content signature is invalid.
    """
    # Size check first so oversized payloads fail immediately with a clear error
    max_bytes = max_mb * 1024 * 1024
    if size_bytes > max_bytes:
        actual_mb = size_bytes / (1024 * 1024)
        raise FileValidationError(
            f"File size {actual_mb:.1f} MB exceeds the {max_mb} MB limit for image uploads",
            constraint="size",
        )

    # MIME type check (strip optional parameters such as "; charset=utf-8")
    ct = (content_type or "").lower().split(";")[0].strip()
    if ct not in ALLOWED_IMAGE_MIME_TYPES:
        raise FileValidationError(
            f"File type '{ct}' is not permitted. "
            f"Allowed types: {', '.join(sorted(ALLOWED_IMAGE_MIME_TYPES))}",
            constraint="mime_type",
        )

    # Extension check
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_IMAGE_EXTENSIONS:
        raise FileValidationError(
            f"File extension '{ext}' is not permitted. "
            f"Allowed extensions: {', '.join(sorted(ALLOWED_IMAGE_EXTENSIONS))}",
            constraint="extension",
        )

    # Magic-byte verification to block spoofed Content-Type uploads
    if file_bytes is not None and not _matches_image_magic(file_bytes):
        raise FileValidationError(
            "File contents do not match a valid JPEG, PNG, or WEBP image.",
            constraint="content_signature",
        )


def generate_thumbnail(
    image_bytes: bytes,
    size: tuple[int, int] = (256, 256),
) -> bytes:
    """Generate a thumbnail from raw image bytes.

    Args:
        image_bytes: Source image in any PIL-supported format.
        size: Maximum (width, height) for the thumbnail.

    Returns:
        JPEG-encoded thumbnail bytes.
    """
    img = Image.open(io.BytesIO(image_bytes))
    img.thumbnail(size, Image.LANCZOS)

    # Convert to RGB to ensure JPEG compatibility (removes alpha if present)
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")

    output = io.BytesIO()
    img.save(output, format="JPEG", quality=85, optimize=True)
    return output.getvalue()


def save_image(
    image_bytes: bytes,
    task_id: int,
    evidence_record_id: int,
    original_filename: str,
    upload_base_dir: str = "./uploads",
) -> str:
    """Save an image file to the structured upload directory.

    Path pattern: ``{upload_base_dir}/images/{task_id}/{evidence_record_id}_{filename}``

    Args:
        image_bytes: Raw image bytes to write.
        task_id: ID of the owning Task.
        evidence_record_id: ID of the EvidenceRecord this file belongs to.
        original_filename: Original filename provided by the client.
        upload_base_dir: Base directory for all uploads.

    Returns:
        Relative file path (from upload_base_dir) of the saved file.
    """
    # Sanitise filename and verify containment inside upload_base_dir
    safe_filename = _sanitize_filename(original_filename, fallback="image")
    base_dir = Path(upload_base_dir)
    dest_dir = base_dir / "images" / str(int(task_id))
    dest_dir.mkdir(parents=True, exist_ok=True)

    dest_path = _resolve_within_base(base_dir, dest_dir / f"{int(evidence_record_id)}_{safe_filename}")
    dest_path.write_bytes(image_bytes)

    logger.debug("Image saved: %s", dest_path)
    return str(dest_path)
