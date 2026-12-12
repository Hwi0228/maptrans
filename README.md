# MapTrans

CLI starter for replacing Japanese text in PDF maps with Korean while retaining the original layout.

## Status (0.1.0)

- PDF page rendering and OCR pipeline with bounding boxes.
- Translation adapters: local Argos Translate and optional Google Cloud Translation.
- Translation cache/review JSON.
- PDF pages are renderered, OCR regions are inpainted, and Korean text is drawn in the original areas.
- MVP limitations: complex backgrounds and text overlaying map lines require manual review.

## Install

Python 3.10+ recommended.


```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -U pip
pip install -e ".[ocr,local-translation]"
```

For cloud translation, install additionally `.[cloud-translation]` and configure Google Cloud credentials with `GOOGLE_APPLICATION_CREDENTIALS`. Cloud usage may incur charges.

PaddleOCR may require a platform-specific PaddlePaddle wheel. If installation fails, install the matching PaddlePaddle build first.

## Commands

```powershell
maptrans run M11.pdf -o translated.pdf
maptrans ocr M11.pdf -o ocr.json
maptrans translate ocr.json -o translations.json --engine hybrid
maptrans build M11.pdf translations.json -o translated.pdf
maptrans review translations.json
```

@hybrid` tries an installed Argos Translate Japanese’-Korean package first, then Google Cloud Translation if environment credentials are available. Argos does not include every language pair by default; the ja->ko package must be installed separately. The CLI does not silently call the paid cloud service: cloud fallback only runs when `GOOGLE_APPLICATION_CREDENTIALS` is set.

If neither engine is ready, the CLI reports what to install or configure.

> Note: this is an initial MVP starter. Review the generated JSON before building and check the output manually.
