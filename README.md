# MapTrans

CLI starter for replacing Japanese text in PDF maps with Korean while retaining the original layout.

## Status (0.1.0)

- PDF page rendering and OCR pipeline with bounding boxes.
- Translation adapters: local Argos Translate and optional Google Cloud Translation.
- Translation review JSON.
- PDF pages are rendered, OCR regions are inpainted, and Korean text is drawn in the original areas.
- MVP limitations: complex backgrounds and text overlapping map lines require manual review.

## Install

Python 3.10+ recommended.

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -U pip
pip install -e ".[ocr,local-translation]"
```

For cloud translation, additionally install `.[cloud-translation]` and configure Google Cloud credentials with `GOOGLE_APPLICATION_CREDENTIALS`. Cloud usage may incur charges.

PaddleOCR may require a platform-specific PaddlePaddle wheel. If installation fails, install the matching PaddlePaddle build first.

## Commands

```powershell
maptrans run M11.pdf -o translated.pdf
maptrans ocr M11.pdf -o ocr.json
maptrans translate ocr.json -o translations.json --engine hybrid
maptrans build M11.pdf translations.json -o translated.pdf
maptrans review translations.json
```

`hybrid` tries an installed Argos Translate Japanese-to-Korean package first, then Google Cloud Translation if environment credentials are available. Argos does not include every language pair by default; the ja-to-ko package must be installed separately. Cloud fallback only runs when `GOOGLE_APPLICATION_CREDENTIALS` is set.

If neither engine is ready, the CLI reports what to install or configure.

> This is an initial MVP. Review the generated JSON before building and check the output manually.
