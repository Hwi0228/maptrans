from __future__ import annotations

import xml.etree.ElementTree as ET

import fitz

from maptrans.models import OCRDocument, TextRegion
from maptrans.render import build_svg


def test_replaces_one_vector_path_per_character_and_keeps_map_art(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "translated.svg"

    pdf = fitz.open()
    page = pdf.new_page(width=200, height=100)
    page.draw_rect(
        fitz.Rect(20, 20, 28, 32), color=None, fill=(1.0, 0.0, 0.0)
    )
    page.draw_rect(
        fitz.Rect(32, 20, 40, 32), color=None, fill=(1.0, 0.0, 0.0)
    )
    page.draw_line((12, 46), (50, 46), color=(0.0, 0.0, 1.0), width=1)
    pix = page.get_pixmap()
    pdf.save(source)
    pdf.close()

    document = OCRDocument(
        source_file=str(source),
        dpi=72,
        page_width=pix.width,
        page_height=pix.height,
        pages=[
            [
                TextRegion(
                    id=0,
                    text="東京",
                    translation="서울",
                    bbox=[15, 18, 45, 42],
                    confidence=0.99,
                )
            ]
        ],
    )

    report = build_svg(source, document, output)
    root = ET.fromstring(output.read_text(encoding="utf-8"))
    namespace = {"svg": "http://www.w3.org/2000/svg"}
    text = root.findall(".//svg:text", namespace)
    paths = root.findall(".//svg:path", namespace)

    assert report.vector_glyph_regions == 1
    assert report.unmatched_region_ids == []
    assert len(text) == 1
    assert text[0].text == "서울"
    assert text[0].get("font-family") == "Pretendard, sans-serif"
    assert text[0].get("fill") == "#ff0000"
    assert 10.0 <= float(text[0].get("font-size")) <= 14.0
    assert len(paths) == 1  # the blue map line remains


def test_native_pdf_text_remains_supported(tmp_path):
    source = tmp_path / "native.pdf"
    output = tmp_path / "native.svg"

    pdf = fitz.open()
    page = pdf.new_page(width=200, height=100)
    page.insert_text((20, 40), "Tokyo", fontsize=14, color=(0, 0.5, 0))
    pix = page.get_pixmap()
    rect = page.search_for("Tokyo")[0]
    pdf.save(source)
    pdf.close()

    document = OCRDocument(
        source_file=str(source),
        dpi=72,
        page_width=pix.width,
        page_height=pix.height,
        pages=[
            [
                TextRegion(
                    id=0,
                    text="Tokyo",
                    translation="도쿄",
                    bbox=[rect.x0 - 1, rect.y0 - 1, rect.x1 + 1, rect.y1 + 1],
                    confidence=0.99,
                )
            ]
        ],
    )

    report = build_svg(source, document, output)
    root = ET.fromstring(output.read_text(encoding="utf-8"))
    namespace = {"svg": "http://www.w3.org/2000/svg"}
    texts = root.findall(".//svg:text", namespace)

    assert report.native_text_regions == 1
    assert report.unmatched_region_ids == []
    assert any(node.text == "도쿄" for node in texts)
    assert "Tokyo" not in "".join(root.itertext())


def test_unmatched_ocr_region_is_not_overlaid(tmp_path):
    source = tmp_path / "source.pdf"
    output = tmp_path / "translated.svg"

    pdf = fitz.open()
    page = pdf.new_page(width=200, height=100)
    page.draw_rect(fitz.Rect(10, 10, 190, 90), color=(0, 0, 0))
    pix = page.get_pixmap()
    pdf.save(source)
    pdf.close()

    document = OCRDocument(
        source_file=str(source),
        dpi=72,
        page_width=pix.width,
        page_height=pix.height,
        pages=[
            [
                TextRegion(
                    id=7,
                    text="存在しない文字",
                    translation="없는 글자",
                    bbox=[30, 30, 150, 60],
                )
            ]
        ],
    )

    report = build_svg(source, document, output)
    assert report.matched_regions == 0
    assert report.unmatched_region_ids == [7]
    assert "없는 글자" not in output.read_text(encoding="utf-8")
