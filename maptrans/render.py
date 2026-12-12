from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import fitz

from .glyph_matcher import TextReplacement, match_glyph_paths
from .models import OCRDocument, TextRegion
from .ocr import validate_single_page_pdf
from .text_matcher import match_ocr_regions
from .vector_cleaner import remove_glyph_paths, remove_matched_text
from .vector_export import append_translations


@dataclass(frozen=True)
class RenderReport:
    matched_regions: int
    unmatched_region_ids: list[int]
    vector_glyph_regions: int = 0
    native_text_regions: int = 0


def _native_text_style(
    page: fitz.Page,
    rect: fitz.Rect,
    region: TextRegion,
) -> TextReplacement:
    best_span = None
    best_overlap = 0.0
    data = page.get_text("dict")
    for block in data.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                span_rect = fitz.Rect(span.get("bbox", (0, 0, 0, 0)))
                intersection = span_rect & rect
                if intersection.is_empty:
                    continue
                overlap = intersection.get_area() / max(span_rect.get_area(), 1e-6)
                if overlap > best_overlap:
                    best_overlap = overlap
                    best_span = span

    if best_span:
        color_value = int(best_span.get("color", 0x191919))
        color = (
            ((color_value >> 16) & 255) / 255,
            ((color_value >> 8) & 255) / 255,
            (color_value & 255) / 255,
        )
        size = float(best_span.get("size", rect.height))
    else:
        color = (0.10, 0.10, 0.10)
        size = max(1.0, rect.height * 0.95)

    display_rect = rect * page.rotation_matrix
    return TextReplacement(
        region_id=region.id,
        text=region.translation,
        rect=display_rect,
        font_size=size,
        fill_color=color,
        fill_opacity=1.0,
        vertical=display_rect.height > display_rect.width * 1.35,
    )


def build_svg(
    source: Path,
    doc: OCRDocument,
    output: Path,
    font_path: str | None = None,
    dpi: int | None = None,
) -> RenderReport:
    """Replace outlined glyph paths or native text, preserving all other vectors."""
    del dpi  # OCR pixel dimensions define coordinate scaling.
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
        glyph_matches, _ = match_glyph_paths(
            page, regions, doc.page_width, doc.page_height
        )
        glyph_ids = {match.region_id for match in glyph_matches}
        remaining_regions = [
            region for region in regions if region.id not in glyph_ids
        ]

        # Fallback for PDFs whose labels remain selectable native PDF text.
        native_matches, _ = match_ocr_regions(
            page, remaining_regions, doc.page_width, doc.page_height
        )
        region_by_id = {region.id: region for region in regions}
        native_replacements = [
            _native_text_style(page, match.rect, region_by_id[match.region_id])
            for match in native_matches
            if match.region_id in region_by_id
        ]

        remove_glyph_paths(page, glyph_matches)
        remove_matched_text(page, native_matches)

        svg_source = page.get_svg_image(text_as_path=False)
        replacements = [match.replacement for match in glyph_matches]
        replacements.extend(native_replacements)
        svg = append_translations(svg_source, page, replacements, font_path)

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(svg, encoding="utf-8")

    matched_ids = glyph_ids | {match.region_id for match in native_matches}
    unmatched_ids = [
        region.id for region in regions if region.id not in matched_ids
    ]
    return RenderReport(
        matched_regions=len(matched_ids),
        unmatched_region_ids=unmatched_ids,
        vector_glyph_regions=len(glyph_matches),
        native_text_regions=len(native_matches),
    )
