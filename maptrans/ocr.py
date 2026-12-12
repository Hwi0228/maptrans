from pathlib import Path

import fitz
import numpy as np
from PIL import Image

from .models import OCRDocument, TextRegion


class PDFPageCountError(ValueError):
    """Raised when an input PDF does not contain exactly one page."""


def validate_single_page_pdf(pdf_path: Path) -> None:
    try:
        with fitz.open(pdf_path) as pdf:
            page_count = pdf.page_count
    except Exception as exc:
        raise ValueError(f"Could not open PDF: {pdf_path}: {exc}") from exc
    if page_count != 1:
        raise PDFPageCountError(
            f"MapTrans currently accepts exactly one PDF page; got {page_count}."
        )


def render_pdf(pdf_path: Path, dpi: int = 220) -> list[Image.Image]:
    validate_single_page_pdf(pdf_path)
    with fitz.open(pdf_path) as doc:
        page = doc[0]
        pix = page.get_pixmap(matrix=fitz.Matrix(dpi / 72, dpi / 72), alpha=False)
        return [Image.frombytes("RGB", [pix.width, pix.height], pix.samples)]


def _make_ocr():
    try:
        from paddleocr import PaddleOCR
    except ImportError as exc:
        raise RuntimeError(
            "OCR dependency missing. Reinstall MapTrans with the [ocr] extra."
        ) from exc

    return PaddleOCR(
        lang="japan",
        use_doc_orientation_classify=False,
        use_doc_unwarping=False,
        use_textline_orientation=False,
    )


def _result_payload(result):
    """Normalize PaddleOCR 3.x Result objects and plain dictionaries."""
    payload = getattr(result, "json", result)
    if callable(payload):
        payload = payload()
    if isinstance(payload, dict) and "res" in payload:
        payload = payload["res"]
    return payload if isinstance(payload, dict) else {}


def run_ocr(pdf_path: Path, dpi: int = 220) -> OCRDocument:
    pages = render_pdf(pdf_path, dpi)
    engine = _make_ocr()
    results: list[list[TextRegion]] = []

    for image in pages:
        raw_results = engine.predict(np.asarray(image))
        regions: list[TextRegion] = []
        idx = 0

        for result in raw_results:
            data = _result_payload(result)
            texts = data.get("rec_texts", [])
            scores = data.get("rec_scores", [])
            boxes = data.get("rec_boxes", [])

            for text, confidence, box in zip(texts, scores, boxes):
                if not text or not str(text).strip():
                    continue
                x0, y0, x1, y1 = [float(value) for value in box[:4]]
                regions.append(
                    TextRegion(
                        id=idx,
                        text=str(text).strip(),
                        bbox=[x0, y0, x1, y1],
                        confidence=float(confidence),
                    )
                )
                idx += 1

        results.append(regions)

    width, height = pages[0].size
    return OCRDocument(
        source_file=str(pdf_path),
        dpi=dpi,
        page_width=width,
        page_height=height,
        pages=results,
    )
