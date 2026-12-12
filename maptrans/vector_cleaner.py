from __future__ import annotations

import fitz

from .text_matcher import TextMatch


def remove_matched_text(page: fitz.Page, matches: list[TextMatch]) -> int:
    """Remove matched text glyphs transparently, preserving images and vector paths."""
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

    # text=0 removes text; images=0 and graphics=0 preserve original artwork.
    page.apply_redactions(images=0, graphics=0, text=0)
    return len(unique_rects)
