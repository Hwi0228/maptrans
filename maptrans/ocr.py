from pathlib import Path
from typing import Any
import fitz
from PIL import Image
import numpy as np
from .models import OCRDocument, TextRegion

def render_pdf(pdf_path: Path, dpi: int = 220) -> list[Image.Image]:
    doc = fitz.open(pdf_path)
    scale = dpi / 72
    pages = []
    for page in doc:
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        pages.append(Image.frombytes("RGB", [pix.width, pix.height], pix.samples))
    return pages

def _make_ocr():
    try:
        from paddleocr import PaddleOCR
    except ImportError as exc:
        raise RuntimeError(
            'OCR dependency missing. Install with: pip install -e ".[ocr]"'
        ) from exc
    # PaddleOCR 2.x API. If using a future major release, adapt this factory.
    return PaddleOCR(use_angle_cls=True, lang="japan", show_log=False)

def run_ocr(pdf_path: Path, dpi: int = 220) -> OCRDocument:
    pages = render_pdf(pdf_path, dpi)
    engine = _make_ocr()
    results: list[list[TextRegion]] = []
    for image in pages:
        raw = engine.ocr(np.asarray(image), cls=True)
        regions: list[TextRegion] = []
        idx = 0
        for line in (raw[0] or []) if raw else []:
            points, recognition = line
            text, confidence = recognition
            if not text or not text.strip():
                continue
            xs = [float(p[0]) for p in points]
            ys = [float(p[1]) for p in points]
            regions.append(TextRegion(
                id=idx, text=text.strip(),
                bbox=[min(xs), min(ys), max(xs), max(ys)],
                confidence=float(confidence),
            ))
            idx += 1
        results.append(regions)
    width, height = pages[0].size if pages else (0, 0)
    return OCRDocument(
        source_file=str(pdf_path), dpi=dpi,
        page_width=width, page_height=height, pages=results,
    )
