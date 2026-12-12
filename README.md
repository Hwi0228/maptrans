# MapTrans

Japanese-to-Korean map/document translation CLI.

MapTrans currently accepts single-page PDF input and produces a single SVG output. PDFs containing two or more pages are rejected before OCR or translation starts.

## Install (Windows PowerShell, no venv)

    py -m pip install --user --upgrade "maptrans[ocr] @ git+https://github.com/Hwi0228/maptrans.git"

## Vector glyph replacement

1. The PDF page is rasterized only as an OCR input. It is never used as the SVG page background.
2. OCR boxes are mapped back to PDF coordinates.
3. MapTrans inspects the PDF's vector drawing objects. For outlined labels, it looks for one filled vector path per recognized source character inside the OCR box.
4. It selects the highest-overlap glyph candidates and removes them with transparent, path-only redactions. Images, native text, and other vector drawings are preserved.
5. The Korean translation is inserted as editable SVG text, using the original glyph paths' dominant fill color, opacity, and an estimated size based on their vector bounds.
6. If the source retains selectable PDF text instead of outlined paths, a native-text replacement fallback is used.

The SVG contains original vector paths and original embedded raster objects; there is no page-sized PNG background.

## Matching assumptions and limitations

- Outlined labels are expected to contain one filled vector path object per source character. If the full expected character count cannot be matched, that label is left unchanged rather than partially erased.
- Stroke-only glyphs are deliberately not removed because they are harder to distinguish safely from map linework.
- The original font metadata no longer exists after text is converted to paths. Font size is therefore estimated from the glyph bounds, and the replacement uses Pretendard Regular.
- The original fill color and fill opacity are sampled from the selected glyph paths.
- Transparent removal cannot reconstruct a background that was painted over before the glyphs.
- Scanned/raster-only page content remains raster because it is already an embedded image in the source PDF.

## Pretendard

MapTrans uses the Pretendard font family. When a local Pretendard Regular OTF/TTF is detected, it is embedded in the resulting SVG. Otherwise the SVG references the installed system font family and falls back to sans-serif.

Install the official font or pass the font file explicitly:

    py -m maptrans run .\input.pdf -o .\translated.svg --font "C:\path\to\Pretendard-Regular.otf"

Official font source: https://github.com/orioncactus/pretendard

## DeepL API (default)

Set your API key in the DEEPL_AUTH_KEY environment variable. Do not put the key in source code or commit it to Git.

For the current PowerShell session:

    $env:DEEPL_AUTH_KEY = "YOUR_DEEPL_API_KEY"

DeepL translation is sent in batches of up to 50 OCR regions per request.

## Commands

    py -m maptrans run .\input.pdf -o .\translated.svg
    py -m maptrans run .\input.pdf -o .\translated.svg --engine deepl
    py -m maptrans run .\input.pdf -o .\translated.svg --font "C:\path\to\Pretendard-Regular.otf"
    py -m maptrans ocr .\input.pdf -o .\ocr.json
    py -m maptrans translate .\ocr.json -o .\translations.json
    py -m maptrans build .\input.pdf .\translations.json -o .\translated.svg
    py -m maptrans review .\translations.json

A multi-page PDF produces a clear error, for example: "MapTrans currently accepts exactly one PDF page; got 2."
