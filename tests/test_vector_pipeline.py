from __future__ import annotations

import xml.etree.ElementTree as ET

import fitz
import pytest

from maptrans.models import OCRDocument, TextRegion
from maptrans.render import build_svg


def _font_path() -> str:
    from maptrans.vector_export import find_korean_font

    try:
        return find_korean_font()
    except RuntimeError:
        pytest.skip("A local Korean font is required for this SVG export test.")


@pytest.mark.parametrize("rotation", [0, 90])
def test_vector_export_removes_native_text_and_keeps_vector_art(tmp_path, rotation):
    source = tmp_path / "source.pdf"
    output = tmp_path / "translated.svg"

    pdf = fitz.open()
    page = pdf.new_page(width=300, height=180)
    page.draw_line((20, 20), (280, 20), color=(0, 0, 1), width=2)
    page.insert_text((40, 80), "Tokyo", fontsize=18)
    page.set_rotation(rotation)
    pix = page.get_pixmap(matrix=fitz.Matrix(220 / 72, 220 / 72))
    text_rect = page.search_for("Tokyo")[0] * page.rotation_matrix
    page_width, page_height = pix.width, pix.height
    scale_x = page_width / page.rect.width
    scale_y = page_height / page.rect.height
    bbox = [
        text_rect.x0 * scale_x - 2,
        text_rect.y0 * scale_y - 2,
        text_rect.x1 * scale_x + 2,
        text_rect.y1 * scale_y + 2,
    ]
    pdf.save(source)
    pdf.close()

    document = OCRDocument(
        source_file=str(source),
        dpi=220,
        page_width=page_width,
        page_height=page_height,
        pages=[
            [
                TextRegion(
                    id=0,
                    text="Tokyo",
                    translation="Seoul",
                    bbox=bbox,
                    confidence=0.99,
                )
            ]
        ],
    )

    report = build_svg(source, document, output, _font_path())
    root = ET.fromstring(output.read_text(encoding="utf-8"))
    namespace = {"svg": "http://www.w3.org/2000/svg"}

    assert report.matched_regions == 1
    assert report.unmatched_region_ids == []
    assert "Seoul" in "".join(root.itertext())
    assert "Tokyo" not in "".join(root.itertext())
    assert root.findall(".//svg:path", namespace)
    assert not root.findall(".//svg:image", namespace)


def test_unmatched_ocr_region_is_reported_and_not_overlayed(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "translated.svg"

    pdf = fitz.open()
    page = pdf.new_page(width=200, height=100)
    page.draw_rect(fitz.Rect(10, 10, 190, 90), color=(0, 0, 0))
    pdf.save(source)
    pdf.close()

    document = OCRDocument(
        source_file=str(source),
        dpi=220,
        page_width=611,
        page_height=306,
        pages=[
            [
                TextRegion(
                    id=7,
                    text="存在しない文字",
                    translation="unmatched",
                    bbox=[30, 30, 150, 60],
                )
            ]
        ],
    )

    report = build_svg(source, document, output)
    assert report.matched_regions == 0
    assert report.unmatched_region_ids == [7]
    assert "unmatched" not in output.read_text(encoding="utf-8")
