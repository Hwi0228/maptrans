# MapTrans

Japanese-to-Korean map/document translation CLI.

MapTrans currently accepts single-page PDF input and produces a single SVG output. PDFs containing two or more pages are rejected before OCR or translation starts.

## Install (Windows PowerShell, no venv)

Python 3.10+ and pip are required. Install directly from GitHub into your user-level Python packages:

    py -m pip install --user --upgrade "maptrans[ocr] @ git+https://github.com/Hwi0228/maptrans.git"

Run:

    py -m maptrans --help
    py -m maptrans run .\input.pdf -o .\translated.svg

## Vector output model

1. Validate that the PDF contains exactly one page.
2. Rasterize the page only for Japanese OCR. This raster is not used as the SVG page background.
3. Match OCR regions against extractable native PDF text using text similarity and geometric overlap.
4. Transparently redact matched text glyphs while preserving PDF vector graphics and image objects.
5. Export the edited page with PyMuPDF's SVG exporter.
6. Add Korean translations as editable SVG text elements and embed the selected font.

The SVG retains native vector artwork as SVG drawing elements. Raster images already embedded in the source PDF remain raster image elements; they are not converted into artificial vectors.

## Important limitations

- Scanned PDFs: a scanned page is an image, not native vector artwork. Its image remains raster in the SVG.
- Outlined text: text converted to vector outlines is no longer extractable as PDF text. MapTrans does not guess which paths are glyphs, so these regions are reported as unmatched and are not translated over.
- Unmatched OCR: if OCR text cannot be confidently matched to native PDF text, the original content is left untouched and a warning is shown. This avoids deleting nearby labels or graphics.
- Overpainted backgrounds: transparent text removal reveals only content that actually exists underneath the glyphs. It cannot reconstruct obscured map lines or textures.

Use --font to select a Korean TTF/OTF font if automatic font discovery fails.

## DeepL API (default)

Set your API key in the DEEPL_AUTH_KEY environment variable. Do not put the key in source code or commit it to Git.

For the current PowerShell session:

    $env:DEEPL_AUTH_KEY = "YOUR_DEEPL_API_KEY"

To save it for your Windows user account:

    [Environment]::SetEnvironmentVariable("DEEPL_AUTH_KEY", "YOUR_DEEPL_API_KEY", "User")
    $env:DEEPL_AUTH_KEY = [Environment]::GetEnvironmentVariable("DEEPL_AUTH_KEY", "User")

DeepL translation is sent in batches of up to 50 OCR regions per request.

## Translation engines

- DeepL (default): Japanese (JA) to Korean (KO) through DeepL API Free. Requires DEEPL_AUTH_KEY.
- Hybrid: uses DeepL when DEEPL_AUTH_KEY is set; otherwise tries local Argos Translate.
- Local: Argos Translate Japanese-to-Korean model.

## Commands

    py -m maptrans run .\input.pdf -o .\translated.svg
    py -m maptrans run .\input.pdf -o .\translated.svg --engine deepl
    py -m maptrans translate .\ocr.json -o .\translations.json --engine deepl
    py -m maptrans translate .\ocr.json -o .\translations.json --engine local
    py -m maptrans ocr .\input.pdf -o .\ocr.json
    py -m maptrans build .\input.pdf .\translations.json -o .\translated.svg
    py -m maptrans review .\translations.json

A multi-page PDF produces a clear error, for example: "MapTrans currently accepts exactly one PDF page; got 2."
