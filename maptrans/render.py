from pathlib import Path
import cv2
import fitz
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from .models import OCRDocument

def _font_path(custom: str | None = None) -> str:
    candidates = [
        custom,
        r"C:\Windows\Fonts\malgun.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/nanum/NanumGothic.ttf",
    ]
    for path in candidates:
        if path and Path(path).exists():
            return path
    raise RuntimeError("Korean font not found. Pass --font with a Korean TTF/OTF font path.")

def build_pdf(source: Path, doc: OCRDocument, output: Path, font_path: str | None = None, dpi: int | None = None):
    font_path = _font_path(font_path)
    render_dpi = dpi or doc.dpi
    scale = render_dpi / 72
    src = fitz.open(source)
    out = fitz.open()
    for page_index, page in enumerate(src):
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), alpha=False)
        image = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
        if page_index < len(doc.pages):
            arr = cv2.cvtColor(np.asarray(image), cv2.COLOR_RGB2BGR)
            mask = np.zeros(arr.shape[:2], dtype=np.uint8)
            for region in doc.pages[page_index]:
                x0, y0, x1, y1 = map(int, region.bbox)
                pad = max(2, int((y1-y0) * 0.12))
                cv2.rectangle(mask, (max(0,x0-pad), max(0,y0-pad)),
                              (min(mask.shape[1]-1,x1+pad), min(mask.shape[0]-1,y1+pad)), 255, -1)
            if mask.any():
                arr = cv2.inpaint(arr, mask, 3, cv2.INPAINT_TELEA)
            image = Image.fromarray(cv2.cvtColor(arr, cv2.COLOR_BGR2RGB))
            draw = ImageDraw.Draw(image)
            for region in doc.pages[page_index]:
                if not region.translation:
                    continue
                x0, y0, x1, y1 = region.bbox
                box_h = max(10, y1-y0)
                # Shrink font until it fits the original text rectangle.
                size = max(8, int(box_h * 0.82))
                while size > 7:
                    font = ImageFont.truetype(font_path, size)
                    bounds = draw.textbbox((0,0), region.translation, font=font)
                    if bounds[2]-bounds[0] <= max(12, x1-x0) * 1.5 and bounds[3]-bounds[1] <= box_h * 1.5:
                        break
                    size -= 1
                draw.text((x0, y0), region.translation, font=font, fill=(25,25,25), stroke_width=0)
        buf = __import__("io").BytesIO()
        image.save(buf, format="PNG")
        new_page = out.new_page(width=page.rect.width, height=page.rect.height)
        new_page.insert_image(new_page.rect, stream=buf.getvalue())
    output.parent.mkdir(parents=True, exist_ok=True)
    out.save(output, deflate=True)
    out.close()
    src.close()
