from __future__ import annotations

import base64
import os
import xml.etree.ElementTree as ET
from pathlib import Path

import fitz
from PIL import ImageFont

from .glyph_matcher import TextReplacement

SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", SVG_NS)


def _windows_registered_pretendard() -> list[Path]:
    if os.name != "nt":
        return []
    try:
        import winreg

        roots = [
            (
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows NT\CurrentVersion\Fonts",
            ),
            (
                winreg.HKEY_LOCAL_MACHINE,
                r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts",
            ),
        ]
        found: list[Path] = []
        windows_dir = Path(os.environ.get("WINDIR", r"C:\Windows"))
        for hive, key_path in roots:
            try:
                with winreg.OpenKey(hive, key_path) as key:
                    for index in range(winreg.QueryInfoKey(key)[1]):
                        name, value, _ = winreg.EnumValue(key, index)
                        if "pretendard" not in name.casefold():
                            continue
                        candidate = Path(str(value))
                        if not candidate.is_absolute():
                            candidate = windows_dir / "Fonts" / candidate
                        if candidate.is_file():
                            found.append(candidate)
            except OSError:
                continue
        return found
    except ImportError:
        return []


def find_pretendard_font(custom: str | None = None) -> str | None:
    """Find a local Pretendard file to embed; otherwise use the system font."""
    if custom:
        candidate = Path(custom).expanduser()
        if not candidate.is_file():
            raise FileNotFoundError(f"Font file not found: {candidate}")
        return str(candidate.resolve())

    local_app_data = Path(os.environ.get("LOCALAPPDATA", ""))
    candidates = [
        Path(r"C:\Windows\Fonts\Pretendard-Regular.otf"),
        Path(r"C:\Windows\Fonts\PretendardVariable.ttf"),
        local_app_data / "Microsoft/Windows/Fonts/Pretendard-Regular.otf",
        local_app_data / "Microsoft/Windows/Fonts/PretendardVariable.ttf",
        Path("/usr/share/fonts/opentype/pretendard/Pretendard-Regular.otf"),
        Path("/usr/local/share/fonts/Pretendard-Regular.otf"),
        Path.home() / ".local/share/fonts/Pretendard-Regular.otf",
        *_windows_registered_pretendard(),
    ]
    for candidate in candidates:
        if candidate.is_file():
            return str(candidate)
    return None


def _append_font_face(root: ET.Element, font_path: str) -> None:
    suffix = Path(font_path).suffix.lower()
    if suffix not in {".otf", ".ttf"}:
        return
    mime, font_format = (
        ("font/otf", "opentype") if suffix == ".otf" else ("font/ttf", "truetype")
    )
    encoded = base64.b64encode(Path(font_path).read_bytes()).decode("ascii")
    defs = root.find(f"{{{SVG_NS}}}defs")
    if defs is None:
        defs = ET.Element(f"{{{SVG_NS}}}defs")
        root.insert(0, defs)
    style = ET.SubElement(defs, f"{{{SVG_NS}}}style", {"type": "text/css"})
    style.text = (
        '@font-face{font-family:"Pretendard";'
        f'src:url("data:{mime};base64,{encoded}") format("{font_format}");'
        "font-style:normal;font-weight:400;}"
    )


def _css_color(color: tuple[float, float, float]) -> str:
    channels = [max(0, min(255, round(float(value) * 255))) for value in color]
    return "#{:02x}{:02x}{:02x}".format(*channels)


def _estimated_text_width(
    text: str, font_size: float, font_path: str | None
) -> float:
    if font_path:
        try:
            font = ImageFont.truetype(font_path, max(1, round(font_size * 10)))
            return float(font.getlength(text)) / 10
        except (OSError, ValueError):
            pass

    units = 0.0
    for char in text:
        if char.isspace():
            units += 0.35
        elif ord(char) >= 0x2E80 or 0xAC00 <= ord(char) <= 0xD7A3:
            units += 1.0
        else:
            units += 0.56
    return units * font_size


def _fit_size(replacement: TextReplacement, font_path: str | None) -> float:
    size = replacement.font_size
    available = (
        replacement.rect.height if replacement.vertical else replacement.rect.width
    )
    if available <= 0:
        return size
    estimated = _estimated_text_width(replacement.text, size, font_path)
    if estimated > available * 0.96:
        size *= (available * 0.96) / estimated
    return max(1.0, size)


def append_translations(
    svg_source: str,
    page: fitz.Page,
    replacements: list[TextReplacement],
    font_path: str | None = None,
) -> str:
    """Add editable Pretendard SVG text using recovered color and size estimates."""
    root = ET.fromstring(svg_source)
    raw_viewbox = root.get("viewBox", "")
    values = [float(value) for value in raw_viewbox.replace(",", " ").split()]
    if len(values) != 4 or values[2] <= 0 or values[3] <= 0:
        rect = page.rect
        view_x, view_y, view_width, view_height = (
            rect.x0, rect.y0, rect.width, rect.height
        )
    else:
        view_x, view_y, view_width, view_height = values

    page_rect = page.rect
    sx = view_width / page_rect.width
    sy = view_height / page_rect.height
    embedded_font = find_pretendard_font(font_path)
    if embedded_font:
        _append_font_face(root, embedded_font)

    for replacement in replacements:
        rect = replacement.rect
        x0 = view_x + (rect.x0 - page_rect.x0) * sx
        y0 = view_y + (rect.y0 - page_rect.y0) * sy
        x1 = view_x + (rect.x1 - page_rect.x0) * sx
        y1 = view_y + (rect.y1 - page_rect.y0) * sy
        scale = (sx + sy) / 2
        font_size = _fit_size(replacement, embedded_font) * scale

        attrs = {
            "font-family": "Pretendard, sans-serif",
            "font-size": f"{font_size:.3f}",
            "font-weight": "400",
            "fill": _css_color(replacement.fill_color),
            "fill-opacity": f"{replacement.fill_opacity:.3f}",
        }
        if replacement.vertical:
            attrs.update(
                {
                    "x": f"{x1 - font_size * 0.10:.3f}",
                    "y": f"{y0 + font_size:.3f}",
                    "writing-mode": "vertical-rl",
                    "text-orientation": "upright",
                }
            )
        else:
            attrs.update(
                {
                    "x": f"{x0:.3f}",
                    "y": f"{y1 - font_size * 0.08:.3f}",
                }
            )

        node = ET.SubElement(root, f"{{{SVG_NS}}}text", attrs)
        node.text = replacement.text

    return ET.tostring(root, encoding="unicode", xml_declaration=True)
