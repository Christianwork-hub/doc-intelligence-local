"""Document parser: PDF (digital + scanned), DOCX, TXT.

Flow:
  1. Try pypdf for digital PDFs (fast path, no OCR).
  2. If text yield is < 100 chars/page → fall back to Tesseract OCR.
  3. DOCX → python-docx.
  4. TXT → direct read.

Returns a list of PageContent objects with text, page number and
a flag indicating whether OCR was used.
"""
from __future__ import annotations

import io
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from app.core.logging import get_logger

logger = get_logger(__name__)

# Optional heavy imports — fail gracefully so the rest of the app can still run
try:
    import pytesseract
    from pdf2image import convert_from_path
    OCR_AVAILABLE = True
except ImportError:
    OCR_AVAILABLE = False
    logger.warning("pytesseract / pdf2image not installed — OCR disabled")

try:
    import pypdf
    PYPDF_AVAILABLE = True
except ImportError:
    PYPDF_AVAILABLE = False

try:
    from docx import Document as DocxDocument
    DOCX_AVAILABLE = True
except ImportError:
    DOCX_AVAILABLE = False


@dataclass
class PageContent:
    page_number: int          # 1-based
    text: str
    ocr_used: bool = False
    source_file: str = ""


@dataclass
class ParsedDocument:
    pages: list[PageContent] = field(default_factory=list)
    total_pages: int = 0
    ocr_used: bool = False
    error: str | None = None

    @property
    def full_text(self) -> str:
        return "\n\n".join(p.text for p in self.pages)


# ── Helpers ───────────────────────────────────────────────────────────────────

_OCR_THRESHOLD = 80   # chars per page below this → OCR


def _ocr_pdf(path: Path) -> list[PageContent]:
    """Convert PDF pages to images and run Tesseract."""
    if not OCR_AVAILABLE:
        raise RuntimeError("OCR dependencies not installed (pytesseract / pdf2image)")

    logger.info("ocr.start", path=str(path))
    images = convert_from_path(str(path), dpi=200)
    pages = []
    for i, img in enumerate(images, start=1):
        text = pytesseract.image_to_string(img, lang="ita+eng")
        pages.append(PageContent(page_number=i, text=text.strip(), ocr_used=True, source_file=path.name))
        logger.debug("ocr.page_done", page=i, chars=len(text))
    return pages


def _parse_pdf_digital(path: Path) -> list[PageContent]:
    """Extract text from digital PDF via pypdf."""
    reader = pypdf.PdfReader(str(path))
    pages = []
    for i, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        pages.append(PageContent(page_number=i, text=text.strip(), ocr_used=False, source_file=path.name))
    return pages


def _needs_ocr(pages: list[PageContent]) -> bool:
    if not pages:
        return True
    avg_chars = sum(len(p.text) for p in pages) / len(pages)
    return avg_chars < _OCR_THRESHOLD


# ── Public API ────────────────────────────────────────────────────────────────

def parse_document(path: Path) -> ParsedDocument:
    """Parse any supported document and return structured page content."""
    suffix = path.suffix.lower()
    logger.info("parser.start", file=path.name, type=suffix)

    try:
        if suffix == ".pdf":
            if PYPDF_AVAILABLE:
                pages = _parse_pdf_digital(path)
            else:
                pages = []

            if _needs_ocr(pages):
                logger.info("parser.ocr_fallback", reason="low_text_yield")
                pages = _ocr_pdf(path)
                ocr_used = True
            else:
                ocr_used = False

        elif suffix in (".docx", ".doc"):
            if not DOCX_AVAILABLE:
                return ParsedDocument(error="python-docx not installed")
            doc = DocxDocument(str(path))
            full_text = "\n".join(p.text for p in doc.paragraphs if p.text.strip())
            pages = [PageContent(page_number=1, text=full_text, source_file=path.name)]
            ocr_used = False

        elif suffix == ".txt":
            text = path.read_text(encoding="utf-8", errors="replace")
            pages = [PageContent(page_number=1, text=text, source_file=path.name)]
            ocr_used = False

        elif suffix in (".png", ".jpg", ".jpeg", ".tiff", ".bmp"):
            if not OCR_AVAILABLE:
                return ParsedDocument(error="OCR not available")
            from PIL import Image
            img = Image.open(path)
            text = pytesseract.image_to_string(img, lang="ita+eng")
            pages = [PageContent(page_number=1, text=text.strip(), ocr_used=True, source_file=path.name)]
            ocr_used = True

        else:
            return ParsedDocument(error=f"Unsupported file type: {suffix}")

        logger.info("parser.done", file=path.name, pages=len(pages), ocr=ocr_used)
        return ParsedDocument(pages=pages, total_pages=len(pages), ocr_used=ocr_used)

    except Exception as exc:
        logger.exception("parser.error", file=path.name, error=str(exc))
        return ParsedDocument(error=str(exc))
