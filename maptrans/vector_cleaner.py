from __future__ import annotations

import fitz

from .glyph_matcher import GlyphMatch
from .text_matcher import TextMatch


def remove_glyph_paths(page: fitz.Page, matches: list[GlyphMatch]) -> int:
    """Delete selected filled glyph paths while retaining other vector artwork."""
    redaction_rects: set[tuple[float, float, float, float]] = set()
    for match in matches:
        for glyph_rect in match.path_rects:
            rect = fitz.Rect(glyph_rect) + (-0.05, -0.05, 0.05, 0.05)
            rect &= page.rect
            if rect.is_empty:
                continue
            key = tuple(round(value, 3) for value in rect)
            if key in redaction_rects:
                continue
            redaction_rects.add(key)
            page.add_redact_annot(rect, fill=False, cross_out=False)

    if not redaction_rects:
        return 0

    # graphics=2 removes only drawings fully contained in the redaction area.
    # Images and selectable PDF text are left alone in this pass.
    page.apply_redactions(images=0, graphics=2, text=1)
    return len(redaction_rects)


def remove_matched_text(page: fitz.Page, matches: list[TextMatch]) -> int:
    """Remove matched selectable PDF text without changing vector paths or images."""
    unique_rects: set[tuple[float, float, float, float]] = set()
    for match in matches:
        rect = match.rect & page.rect
        if rect.is_empty:
            continue
        key = tuple(round(value, 3) for value in rect)
        if key in unique_rects:
            continue
        unique_rects.add(key)
        page.add_redact_annot(rect, fill=False, cross_out=False)

    if not unique_rects:
        return 0

    page.apply_redactions(images=0, graphics=0, text=0)
    return len(unique_rects)
