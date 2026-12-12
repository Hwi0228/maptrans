from pathlib import Path

import fitz
import numpy as np
from PIL import Image

from .models import OCRDocument, TextRegion


def render_pdf(pdf_path: Path, dpi: int = 220) -> list[Image.Image]:
    doc = fitz.open(pdf_path)
    scale = dpi / 72
    pages = []
    for page in doc:
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        pages.append(Image.frombytes("RGB", [pix.width, pix.height], pix.samples))
    doc.close()
    return pages


def _make_ocr():
    try:
        from paddleocr import PaddleOCR
    except ImportError as exc:
        raise RuntimeError(
            "OCR dependency missing. Reinstall MapTrans with the [ocr] extra."
        ) from exc

    # PaddleOCR 3.x API (PaddlePaddle 3.2.0).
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

    width, height = pages[0].size if pages else (0, 0)
    return OCRDocument(
        source_file=str(pdf_path),
        dpi=dpi,
        page_width=width,
        page_height=height,
        pages=results,
    )
