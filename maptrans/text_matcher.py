from __future__ import annotations

import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Iterable

import fitz

from .models import TextRegion


@dataclass(frozen=True)
class TextMatch:
    region_id: int
    rect: fitz.Rect
    similarity: float


def _normalize(value: str) -> str:
    value = unicodedata.normalize("NFKC", value).casefold()
    return "".join(char for char in value if char.isalnum())


def pixel_bbox_to_display_rect(
    page: fitz.Page,
    bbox: list[float],
    page_width: int,
    page_height: int,
) -> fitz.Rect:
    """Convert OCR pixels to the displayed page coordinate space."""
    if page_width <= 0 or page_height <= 0:
        raise ValueError("OCR page dimensions must be positive.")
    page_rect = page.rect
    sx = page_rect.width / page_width
    sy = page_rect.height / page_height
    x0, y0, x1, y1 = bbox
    return fitz.Rect(
        page_rect.x0 + x0 * sx,
        page_rect.y0 + y0 * sy,
        page_rect.x0 + x1 * sx,
        page_rect.y0 + y1 * sy,
    ) & page_rect


def pixel_bbox_to_page_rect(
    page: fitz.Page,
    bbox: list[float],
    page_width: int,
    page_height: int,
) -> fitz.Rect:
    """Convert OCR pixels to PyMuPDF's unrotated page coordinate space."""
    display_rect = pixel_bbox_to_display_rect(
        page, bbox, page_width, page_height
    )
    return display_rect * page.derotation_matrix


def _native_spans(page: fitz.Page) -> list[tuple[str, fitz.Rect]]:
    spans: list[tuple[str, fitz.Rect]] = []
    data = page.get_text("dict")
    for block in data.get("blocks", []):
        if block.get("type") != 0:
            continue
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                text = str(span.get("text", "")).strip()
                if text:
                    rect = fitz.Rect(span["bbox"])
                    if not rect.is_empty:
                        spans.append((text, rect))
    return spans


def match_ocr_regions(
    page: fitz.Page,
    regions: Iterable[TextRegion],
    page_width: int,
    page_height: int,
) -> tuple[list[TextMatch], list[int]]:
    """Match OCR regions to native PDF text using geometry and text similarity."""
    spans = _native_spans(page)
    matches: list[TextMatch] = []
    unmatched: list[int] = []

    for region in regions:
        target = _normalize(region.text)
        if not target:
            unmatched.append(region.id)
            continue

        ocr_rect = pixel_bbox_to_page_rect(
            page, region.bbox, page_width, page_height
        )
        candidates: list[tuple[str, fitz.Rect]] = []
        for text, span_rect in spans:
            intersection = ocr_rect & span_rect
            if intersection.is_empty:
                continue
            span_area = max(span_rect.width * span_rect.height, 1e-6)
            overlap = (intersection.width * intersection.height) / span_area
            center = (span_rect.tl + span_rect.br) / 2
            if overlap >= 0.20 or ocr_rect.contains(center):
                candidates.append((text, span_rect))

        if not candidates:
            unmatched.append(region.id)
            continue

        native = _normalize("".join(text for text, _ in candidates))
        similarity = SequenceMatcher(None, target, native).ratio()
        contains_match = (
            len(target) >= 2 and target in native
        ) or (
            len(native) >= 2 and native in target
        )
        if similarity < 0.25 and not contains_match:
            unmatched.append(region.id)
            continue

        matched_rect = fitz.Rect(candidates[0][1])
        for _, span_rect in candidates[1:]:
            matched_rect |= span_rect
        matches.append(
            TextMatch(region.id, matched_rect & page.rect, similarity)
        )

    return matches, unmatched
