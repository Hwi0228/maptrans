from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from statistics import median
from typing import Iterable

import fitz

from .models import TextRegion
from .text_matcher import pixel_bbox_to_display_rect, pixel_bbox_to_page_rect


@dataclass(frozen=True)
class TextReplacement:
    region_id: int
    text: str
    rect: fitz.Rect
    font_size: float
    fill_color: tuple[float, float, float]
    fill_opacity: float = 1.0
    vertical: bool = False


@dataclass(frozen=True)
class GlyphMatch:
    region_id: int
    path_rects: tuple[fitz.Rect, ...]
    seqnos: tuple[int, ...]
    replacement: TextReplacement


@dataclass(frozen=True)
class _Candidate:
    rect: fitz.Rect
    seqno: int
    score: float
    path: dict


def _character_count(text: str) -> int:
    return sum(1 for char in text if not char.isspace())


def _candidate_score(path: dict, region_rect: fitz.Rect) -> float | None:
    # Outlined glyphs are independent filled paths in the expected source PDF.
    # Stroke-only geometry is skipped so map linework is never treated as text.
    if path.get("type") not in {"f", "fs"} or path.get("fill") is None:
        return None

    rect = fitz.Rect(path.get("rect", fitz.Rect()))
    if rect.is_empty or rect.width <= 0.01 or rect.height <= 0.01:
        return None

    intersection = rect & region_rect
    area = rect.width * rect.height
    if intersection.is_empty or area <= 0:
        return None

    coverage = (intersection.width * intersection.height) / area
    if coverage < 0.78:
        return None

    glyph_scale = min(region_rect.width, region_rect.height)
    if glyph_scale <= 0:
        return None

    long_side = max(rect.width, rect.height)
    short_side = min(rect.width, rect.height)
    size_ratio = long_side / glyph_scale
    aspect_ratio = long_side / short_side

    if not 0.12 <= size_ratio <= 1.55 or aspect_ratio > 5.0:
        return None
    if short_side < glyph_scale * 0.025:
        return None

    center = fitz.Point((rect.x0 + rect.x1) / 2, (rect.y0 + rect.y1) / 2)
    if region_rect.width >= region_rect.height:
        center_offset = abs(center.y - (region_rect.y0 + region_rect.y1) / 2)
        center_limit = max(region_rect.height * 0.42, 0.5)
    else:
        center_offset = abs(center.x - (region_rect.x0 + region_rect.x1) / 2)
        center_limit = max(region_rect.width * 0.42, 0.5)

    if center_offset > center_limit:
        return None

    size_score = max(0.0, 1.0 - abs(size_ratio - 0.88) / 0.88)
    center_score = max(0.0, 1.0 - center_offset / center_limit)
    return 0.68 * coverage + 0.20 * size_score + 0.12 * center_score


def _dominant_fill(paths: list[dict]) -> tuple[tuple[float, float, float], float]:
    colors: list[tuple[float, float, float]] = []
    for path in paths:
        color = path.get("fill")
        if color is not None and len(color) >= 3:
            colors.append(tuple(float(value) for value in color[:3]))

    if not colors:
        return (0.10, 0.10, 0.10), 1.0

    counts = Counter(
        tuple(round(channel, 3) for channel in color) for color in colors
    )
    dominant = counts.most_common(1)[0][0]
    opacity_values = [
        float(
            path.get("fill_opacity")
            if path.get("fill_opacity") is not None
            else 1.0
        )
        for path in paths
        if path.get("fill") is not None
        and tuple(round(channel, 3) for channel in path["fill"][:3]) == dominant
    ]
    return tuple(float(value) for value in dominant), median(opacity_values or [1.0])


def match_glyph_paths(
    page: fitz.Page,
    regions: Iterable[TextRegion],
    page_width: int,
    page_height: int,
) -> tuple[list[GlyphMatch], list[int]]:
    """Find one filled vector path per source character inside each OCR box."""
    drawings = page.get_drawings()
    claimed_seqnos: set[int] = set()
    matches: list[GlyphMatch] = []
    unmatched: list[int] = []

    for region in regions:
        expected = _character_count(region.text)
        if expected == 0:
            unmatched.append(region.id)
            continue

        region_rect = pixel_bbox_to_page_rect(
            page, region.bbox, page_width, page_height
        )
        candidates: list[_Candidate] = []

        for index, path in enumerate(drawings):
            seqno = int(path.get("seqno", index))
            if seqno in claimed_seqnos:
                continue
            score = _candidate_score(path, region_rect)
            if score is None or score < 0.58:
                continue
            candidates.append(
                _Candidate(
                    rect=fitz.Rect(path["rect"]),
                    seqno=seqno,
                    score=score,
                    path=path,
                )
            )

        # Require the full character count to avoid partially erasing a label.
        if len(candidates) < expected:
            unmatched.append(region.id)
            continue

        selected = sorted(
            candidates,
            key=lambda item: (item.score, item.rect.get_area()),
            reverse=True,
        )[:expected]
        if min(item.score for item in selected) < 0.62:
            unmatched.append(region.id)
            continue

        for item in selected:
            claimed_seqnos.add(item.seqno)

        selected_paths = [item.path for item in selected]
        fill_color, fill_opacity = _dominant_fill(selected_paths)
        glyph_sizes = [
            max(item.rect.width, item.rect.height) for item in selected
        ]
        # Outline conversion discards font metadata; visible path bounds are
        # used to estimate the source em size.
        font_size = max(1.0, median(glyph_sizes) * 1.04)
        vertical = region_rect.height > region_rect.width * 1.35
        display_rect = pixel_bbox_to_display_rect(
            page, region.bbox, page_width, page_height
        )

        replacement = TextReplacement(
            region_id=region.id,
            text=region.translation,
            rect=display_rect,
            font_size=font_size,
            fill_color=fill_color,
            fill_opacity=fill_opacity,
            vertical=vertical,
        )
        matches.append(
            GlyphMatch(
                region_id=region.id,
                path_rects=tuple(item.rect for item in selected),
                seqnos=tuple(item.seqno for item in selected),
                replacement=replacement,
            )
        )

    return matches, unmatched
