from __future__ import annotations

import base64
import xml.etree.ElementTree as ET
from pathlib import Path

import fitz
from PIL import ImageFont

from .models import OCRDocument, TextRegion
from .text_matcher import pixel_bbox_to_display_rect

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)


def find_korean_font(custom: str | None = None) -> str:
    candidates = [
        custom,
        r"C:\Windows\Fonts\malgun.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
    ]
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return str(candidate)
    raise RuntimeError(
        "Korean font not found. Pass --font with a Korean TTF/OTF font path."
    )


def _fit_font_px(font_path: str, text: str, width: float, height: float) -> int:
    size = max(8, int(height * 0.82))
    while size > 7:
        font = ImageFont.truetype(font_path, size)
        bounds = font.getbbox(text)
        if (
            bounds[2] - bounds[0] <= max(12, width) * 1.25
            and bounds[3] - bounds[1] <= height * 1.25
        ):
            return size
        size -= 1
    return 8


def _view_box(root: ET.Element, page: fitz.Page) -> tuple[float, float, float, float]:
    raw = root.get("viewBox")
    if raw:
        values = [float(value) for value in raw.replace(",", " ").split()]
        if len(values) == 4 and values[2] > 0 and values[3] > 0:
            return values[0], values[1], values[2], values[3]
    rect = page.rect
    return rect.x0, rect.y0, rect.width, rect.height


def _append_font_face(root: ET.Element, font_path: str) -> None:
    suffix = Path(font_path).suffix.lower()
    font_mime, font_format = {
        ".otf": ("font/otf", "opentype"),
        ".ttc": ("font/collection", "collection"),
    }.get(suffix, ("font/ttf", "truetype"))
    encoded = base64.b64encode(Path(font_path).read_bytes()).decode("ascii")

    defs = root.find(f"{{{SVG_NS}}}defs")
    if defs is None:
        defs = ET.Element(f"{{{SVG_NS}}}defs")
        root.insert(0, defs)
    style = ET.SubElement(defs, f"{{{SVG_NS}}}style", {"type": "text/css"})
    style.text = (
        '@font-face{font-family:"MapTransKorean";'
        f'src:url("data:{font_mime};base64,{encoded}") format("{font_format}");'
        "font-style:normal;font-weight:normal;}"
    )


def append_translations(
    svg_source: str,
    page: fitz.Page,
    document: OCRDocument,
    regions: list[TextRegion],
    font_path: str | None = None,
) -> str:
    """Append editable SVG text nodes in the exported, rotated page coordinate space."""
    root = ET.fromstring(svg_source)
    view_x, view_y, view_width, view_height = _view_box(root, page)
    page_rect = page.rect
    sx = view_width / page_rect.width
    sy = view_height / page_rect.height

    if regions:
        font_file = find_korean_font(font_path)
        _append_font_face(root, font_file)

        for region in regions:
            x0, y0, x1, y1 = region.bbox
            display_box = pixel_bbox_to_display_rect(
                page, region.bbox, document.page_width, document.page_height
            )
            font_px = _fit_font_px(
                font_file, region.translation, x1 - x0, max(1, y1 - y0)
            )
            font_size = font_px * (view_height / document.page_height)
            baseline_px = y0 + max(font_px, ((y1 - y0) + font_px) / 2)
            baseline_display_y = (
                page_rect.y0
                + baseline_px * page_rect.height / document.page_height
            )
            x = view_x + (display_box.x0 - page_rect.x0) * sx
            y = view_y + (baseline_display_y - page_rect.y0) * sy

            node = ET.SubElement(
                root,
                f"{{{SVG_NS}}}text",
                {
                    "x": f"{x:.3f}",
                    "y": f"{y:.3f}",
                    "font-family": "MapTransKorean",
                    "font-size": f"{font_size:.3f}",
                    "fill": "#191919",
                },
            )
            node.text = region.translation

    return ET.tostring(root, encoding="unicode", xml_declaration=True)
