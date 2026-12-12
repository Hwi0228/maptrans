import base64
import html
from pathlib import Path

import cv2
import fitz
import numpy as np
from PIL import Image, ImageFont

from .models import OCRDocument
from .ocr import validate_single_page_pdf


def _font_path(custom: str | None = None) -> str:
    candidates = [
        custom,
        r"C:\Windows\Fonts\malgun.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
    ]
    for path in candidates:
        if path and Path(path).exists():
            return str(path)
    raise RuntimeError("Korean font not found. Pass --font with a Korean TTF/OTF font path.")


def _fit_font(font_path: str, text: str, box_width: float, box_height: float) -> int:
    size = max(8, int(box_height * 0.82))
    while size > 7:
        font = ImageFont.truetype(font_path, size)
        bounds = font.getbbox(text)
        if bounds[2] - bounds[0] <= max(12, box_width) * 1.5 and bounds[3] - bounds[1] <= box_height * 1.5:
            return size
        size -= 1
    return 8


def build_svg(
    source: Path,
    doc: OCRDocument,
    output: Path,
    font_path: str | None = None,
    dpi: int | None = None,
) -> None:
    """Build a single-page SVG with a cleaned page image and SVG text overlays."""
    validate_single_page_pdf(source)
    font_file = _font_path(font_path)
    render_dpi = dpi or doc.dpi
    scale = render_dpi / 72

    with fitz.open(source) as src:
        page = src[0]
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)

    arr = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
    mask = np.zeros(arr.shape[:2], dtype=np.uint8)
    regions = doc.pages[0] if doc.pages else []

    for region in regions:
        x0, y0, x1, y1 = map(int, region.bbox)
        pad = max(2, int((y1 - y0) * 0.12))
        cv2.rectangle(
            mask,
            (max(0, x0 - pad), max(0, y0 - pad)),
            (min(mask.shape[1] - 1, x1 + pad), min(mask.shape[0] - 1, y1 + pad)),
            255,
            -1,
        )

    if mask.any():
        arr = cv2.inpaint(arr, mask, 3, cv2.INPAINT_TELEA)
    background = Image.fromarray(cv2.cvtColor(arr, cv2.COLOR_BGR2RGB))

    import io

    png_buffer = io.BytesIO()
    background.save(png_buffer, format="PNG")
    png_data = base64.b64encode(png_buffer.getvalue()).decode("ascii")

    font_bytes = Path(font_file).read_bytes()
    font_data = base64.b64encode(font_bytes).decode("ascii")
    suffix = Path(font_file).suffix.lower()
    font_mime = "font/otf" if suffix == ".otf" else "font/ttf"
    font_format = "opentype" if suffix == ".otf" else "truetype"
    width, height = background.size

    text_nodes = []
    for region in regions:
        if not region.translation:
            continue
        x0, y0, x1, y1 = region.bbox
        box_h = max(10, y1 - y0)
        font_size = _fit_font(font_file, region.translation, x1 - x0, box_h)
        baseline = y0 + max(font_size, (box_h + font_size) / 2)
        text_nodes.append(
            f'<text x="{x0:.2f}" y="{baseline:.2f}" font-family="MapTransKorean" '
            f'font-size="{font_size}" fill="#191919">{html.escape(region.translation)}</text>'
        )

    svg = f'''<?xml version="1.0" encoding="UTF-8"?>
<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
     width="{width}px" height="{height}px" viewBox="0 0 {width} {height}">
  <defs>
    <style>
      @font-face {{
        font-family: "MapTransKorean";
        src: url("data:{font_mime};base64,{font_data}") format("{font_format}");
      }}
    </style>
  </defs>
  <image x="0" y="0" width="{width}" height="{height}"
         xlink:href="data:image/png;base64,{png_data}"/>
  {''.join(text_nodes)}
</svg>
'''
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(svg, encoding="utf-8")
