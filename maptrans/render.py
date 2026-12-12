from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import fitz

from .models import OCRDocument
from .ocr import validate_single_page_pdf
from .text_matcher import match_ocr_regions
from .vector_cleaner import remove_matched_text
from .vector_export import append_translations


@dataclass(frozen=True)
class RenderReport:
    matched_regions: int
    unmatched_region_ids: list[int]


def build_svg(
    source: Path,
    doc: OCRDocument,
    output: Path,
    font_path: str | None = None,
    dpi: int | None = None,
) -> RenderReport:
    """Preserve PDF vectors and image objects, then add translated SVG text."""
    del dpi  # OCR coordinates already contain their rendered-page dimensions.
    validate_single_page_pdf(source)

    if len(doc.pages) != 1:
        raise ValueError(
            f"OCR data must contain exactly one page; got {len(doc.pages)}."
        )
    if doc.page_width <= 0 or doc.page_height <= 0:
        raise ValueError("OCR page dimensions must be positive.")

    regions = [
        region
        for region in doc.pages[0]
        if region.translation and region.translation.strip()
    ]

    with fitz.open(source) as pdf:
        page = pdf[0]
        matches, unmatched = match_ocr_regions(
            page, regions, doc.page_width, doc.page_height
        )
        remove_matched_text(page, matches)

        # Export native paths and original image objects; never flatten the page.
        svg_source = page.get_svg_image(text_as_path=False)
        matched_ids = {match.region_id for match in matches}
        translated_regions = [
            region for region in regions if region.id in matched_ids
        ]
        svg = append_translations(
            svg_source, page, doc, translated_regions, font_path
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(svg, encoding="utf-8")
    return RenderReport(len(matches), unmatched)
