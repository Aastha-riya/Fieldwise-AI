"""Document extraction pipeline for FIELDWISE AI.

Provides PDF text extraction via PyMuPDF, OCR fallback via pytesseract,
image-to-text extraction, document file validation, and document persistence.
"""
from __future__ import annotations

import io
import logging
from pathlib import Path

try:
    import fitz  # PyMuPDF
    _FITZ_AVAILABLE = True
except (ImportError, OSError) as _fitz_err:
    fitz = None  # type: ignore[assignment]
    _FITZ_AVAILABLE = False

try:
    from pypdf import PdfReader
    _PYPDF_AVAILABLE = True
except ImportError:
    PdfReader = None  # type: ignore[assignment,misc]
    _PYPDF_AVAILABLE = False

import pytesseract
from PIL import Image

from backend.processing.image_analysis import (
    FileValidationError,
    _resolve_within_base,
    _sanitize_filename,
)

logger = logging.getLogger(__name__)
if not _FITZ_AVAILABLE:
    logger.warning(
        "PyMuPDF (fitz) unavailable (%s). Using pure-Python pypdf fallback for PDF text extraction.",
        "missing C++ runtime DLL or package",
    )

# Allowed MIME types and extensions for document uploads (Req 13.2)
ALLOWED_DOCUMENT_MIME_TYPES = {"application/pdf", "image/jpeg", "image/png"}
ALLOWED_DOCUMENT_EXTENSIONS = {".pdf", ".jpg", ".jpeg", ".png"}

_MAX_PDF_PAGES = 300


# ---------------------------------------------------------------------------
# File validation (Req 6.1, 13.2)
# ---------------------------------------------------------------------------


def _matches_document_magic(data: bytes, content_type: str) -> bool:
    """Verify leading magic bytes match PDF, JPEG, or PNG."""
    if len(data) < 5:
        return False
    if content_type == "application/pdf":
        return data[:5] == b"%PDF-"
    if content_type == "image/jpeg":
        return data[:3] == b"\xff\xd8\xff"
    if content_type == "image/png":
        return data[:8] == b"\x89PNG\r\n\x1a\n"
    return False


def validate_document_file(
    content_type: str,
    filename: str,
    size_bytes: int,
    max_mb: int = 50,
    file_bytes: bytes | None = None,
) -> None:
    """Validate a document file upload against allowed types, extensions, size, and signature.

    Args:
        content_type: MIME type reported by the client (e.g. ``"application/pdf"``).
        filename: Original filename provided by the client.
        size_bytes: File size in bytes.
        max_mb: Maximum allowed file size in megabytes (default 50).
        file_bytes: Optional raw bytes to verify magic-byte file signature.

    Raises:
        FileValidationError: when MIME type, extension, size, or signature is invalid.
            The ``constraint`` attribute is one of ``"mime_type"``,
            ``"extension"``, ``"size"``, or ``"content_signature"``.
    """
    max_bytes = max_mb * 1024 * 1024
    if size_bytes > max_bytes:
        actual_mb = size_bytes / (1024 * 1024)
        raise FileValidationError(
            f"File size {actual_mb:.1f} MB exceeds the {max_mb} MB limit for documents",
            constraint="size",
        )

    # Strip any parameters such as "; charset=utf-8"
    ct = (content_type or "").lower().split(";")[0].strip()
    if ct not in ALLOWED_DOCUMENT_MIME_TYPES:
        raise FileValidationError(
            f"File type '{ct}' is not permitted. "
            f"Allowed types: {', '.join(sorted(ALLOWED_DOCUMENT_MIME_TYPES))}",
            constraint="mime_type",
        )

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_DOCUMENT_EXTENSIONS:
        raise FileValidationError(
            f"File extension '{ext}' is not permitted. "
            f"Allowed extensions: {', '.join(sorted(ALLOWED_DOCUMENT_EXTENSIONS))}",
            constraint="extension",
        )

    if file_bytes is not None and not _matches_document_magic(file_bytes, ct):
        raise FileValidationError(
            "File contents do not match a valid PDF, JPEG, or PNG document.",
            constraint="content_signature",
        )


# ---------------------------------------------------------------------------
# PDF text extraction (Req 6.2)
# ---------------------------------------------------------------------------


def extract_text_from_pdf(pdf_bytes: bytes) -> str:
    """Extract all text from a PDF supplied as raw bytes using PyMuPDF.

    Enforces a 300-page hard limit (Req 6.1).  If the PDF contains no
    extractable text (e.g. a scanned document), returns ``""`` so the caller
    can trigger the OCR fallback (Req 6.3).

    Args:
        pdf_bytes: Raw bytes of the PDF file.

    Returns:
        Concatenated text from all pages (pages separated by ``"\\n\\n"``),
        or ``""`` when no text is found.

    Raises:
        ValueError: if the PDF has more than 300 pages.
    """
    if _FITZ_AVAILABLE and fitz is not None:
        try:
            doc = fitz.open(stream=pdf_bytes, filetype="pdf")
        except fitz.FitzError as exc:
            logger.warning("fitz failed to open PDF: %s", exc)
            return ""

        try:
            if len(doc) > _MAX_PDF_PAGES:
                raise ValueError(
                    f"PDF exceeds 300-page limit (got {len(doc)} pages)"
                )

            parts: list[str] = []
            for page in doc:
                try:
                    parts.append(page.get_text("text"))
                except fitz.FitzError as exc:
                    logger.warning("fitz could not read page %d: %s", page.number, exc)

            text = "\n\n".join(parts)
            return "" if not text.strip() else text
        finally:
            doc.close()

    if _PYPDF_AVAILABLE and PdfReader is not None:
        try:
            reader = PdfReader(io.BytesIO(pdf_bytes))
            if len(reader.pages) > _MAX_PDF_PAGES:
                raise ValueError(
                    f"PDF exceeds 300-page limit (got {len(reader.pages)} pages)"
                )
            parts = [(page.extract_text() or "") for page in reader.pages]
            text = "\n\n".join(parts)
            return "" if not text.strip() else text
        except ValueError:
            raise
        except Exception as exc:
            logger.warning("pypdf failed to extract text from PDF: %s", exc)
            return ""

    logger.warning("Neither PyMuPDF nor pypdf is available for PDF extraction.")
    return ""


# ---------------------------------------------------------------------------
# OCR fallback — PDFs and images (Req 6.3, 6.4)
# ---------------------------------------------------------------------------


def extract_text_with_ocr(
    file_bytes: bytes,
    mime_type: str = "application/pdf",
) -> str:
    """Extract text via OCR (pytesseract).

    For PDFs each page is rendered to a raster image at 150 DPI before OCR.
    For image files (JPEG/PNG) the bytes are opened directly as a PIL Image.

    Args:
        file_bytes: Raw bytes of the file.
        mime_type: MIME type of the file; determines the extraction path.
            Use ``"application/pdf"`` for PDFs, ``"image/jpeg"`` or
            ``"image/png"`` for images.

    Returns:
        Concatenated OCR output (PDF pages separated by ``"\\n\\n"``),
        or ``""`` when OCR yields nothing or fails.
    """
    ct = mime_type.lower().split(";")[0].strip()

    if ct == "application/pdf":
        return _ocr_pdf(file_bytes)
    else:
        return _ocr_image_bytes(file_bytes)


def _ocr_pdf(pdf_bytes: bytes) -> str:
    """Render each page of a PDF to a PIL Image and run OCR."""
    if not _FITZ_AVAILABLE or fitz is None:
        logger.warning("PyMuPDF unavailable — skipping raster OCR fallback for PDF.")
        return ""

    matrix = fitz.Matrix(150 / 72, 150 / 72)

    try:
        doc = fitz.open(stream=pdf_bytes, filetype="pdf")
    except fitz.FitzError as exc:
        logger.warning("fitz failed to open PDF for OCR: %s", exc)
        return ""

    parts: list[str] = []
    try:
        for page in doc:
            try:
                pix = page.get_pixmap(matrix=matrix)
                img_bytes = pix.tobytes("png")
                img = Image.open(io.BytesIO(img_bytes))
                page_text = pytesseract.image_to_string(img)
                parts.append(page_text)
            except (fitz.FitzError, pytesseract.TesseractError, Exception) as exc:
                logger.warning("OCR failed on page %d: %s", page.number, exc)
    finally:
        doc.close()

    result = "\n\n".join(parts)
    return "" if not result.strip() else result


def _ocr_image_bytes(image_bytes: bytes) -> str:
    """Run OCR on a single image supplied as raw bytes."""
    try:
        img = Image.open(io.BytesIO(image_bytes))
        result = pytesseract.image_to_string(img)
        return "" if not result.strip() else result
    except pytesseract.TesseractError as exc:
        logger.warning("Tesseract error on image: %s", exc)
        return ""
    except Exception as exc:
        logger.warning("OCR failed on image bytes: %s", exc)
        return ""


# ---------------------------------------------------------------------------
# Image text extraction (Req 6.4)
# ---------------------------------------------------------------------------


def extract_text_from_image(image_bytes: bytes) -> str:
    """Extract text from a JPEG or PNG image using pytesseract.

    This is a thin wrapper over :func:`_ocr_image_bytes`.  Failures are
    logged as warnings; the function never raises.

    Args:
        image_bytes: Raw bytes of the image file.

    Returns:
        Extracted text, or ``""`` on failure.
    """
    try:
        img = Image.open(io.BytesIO(image_bytes))
        result = pytesseract.image_to_string(img)
        return "" if not result.strip() else result
    except pytesseract.TesseractError as exc:
        logger.warning("Tesseract error extracting text from image: %s", exc)
        return ""
    except Exception as exc:
        logger.warning("extract_text_from_image failed: %s", exc)
        return ""


# ---------------------------------------------------------------------------
# Document persistence (Req 6.7)
# ---------------------------------------------------------------------------


def save_document(
    file_bytes: bytes,
    task_id: int,
    evidence_record_id: int,
    original_filename: str,
    upload_base_dir: str = "./uploads",
) -> str:
    """Persist a document file under the structured upload directory.

    Path pattern::

        {upload_base_dir}/documents/{task_id}/{evidence_record_id}_{safe_filename}

    The filename is sanitised (basename only, spaces replaced with
    underscores) to prevent path-traversal attacks.

    Args:
        file_bytes: Raw bytes of the document to store.
        task_id: ID of the owning Task.
        evidence_record_id: ID of the EvidenceRecord this file belongs to.
        original_filename: Original filename provided by the client.
        upload_base_dir: Root directory for all uploads (default ``"./uploads"``).

    Returns:
        Full string path of the saved file.
    """
    safe_filename = _sanitize_filename(original_filename, fallback="document")
    base_dir = Path(upload_base_dir)
    dest_dir = base_dir / "documents" / str(int(task_id))
    dest_dir.mkdir(parents=True, exist_ok=True)

    dest_path = _resolve_within_base(base_dir, dest_dir / f"{int(evidence_record_id)}_{safe_filename}")
    dest_path.write_bytes(file_bytes)

    logger.debug("Document saved: %s", dest_path)
    return str(dest_path)
