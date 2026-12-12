# MapTrans

Japanese-to-Korean map/document translation CLI.

MapTrans accepts **single-page PDF input** and produces a **single SVG output**. PDFs containing two or more pages are rejected before OCR or translation starts.

## Install (Windows PowerShell, no venv)

Python 3.10+ and pip are required. Install directly from GitHub into your user-level Python packages:

    py -m pip install --user --upgrade "maptrans[ocr] @ git+https://github.com/Hwi0228/maptrans.git"

Run:

    py -m maptrans --help
    py -m maptrans run .\input.pdf -o .\translated.svg

## Output model

1. Validate that the PDF contains exactly one page.
2. Rasterize that page for OCR and background cleanup.
3. Detect Japanese text with PaddleOCR and translate it with DeepL.
4. Remove recognized text regions from the page raster using OpenCV inpainting.
5. Write an SVG containing the cleaned page image plus Korean SVG text elements. The selected Korean font is embedded in the SVG.

The page artwork is currently embedded as a PNG image inside the SVG. Korean translations are SVG text elements. This produces a convenient single-file SVG, but the original PDF vector artwork is not yet retained as individual SVG paths.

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

## Notes

- OCR uses PaddleOCR 3.x Japanese.
- SVG dimensions are based on rendered page pixel dimensions at the selected DPI.
- Use --font to select a Korean TTF/OTF font if automatic font discovery fails.
