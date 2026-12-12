# MapTrans

Japanese-to-Korean PDF map/document translation CLI.

## Install (Windows PowerShell, no venv)

Python 3.10+ and pip are required. Install directly from GitHub into your user-level Python packages:

```powershell
py -m pip install --user --upgrade "maptrans[ocr,local-translation] @ git+https://github.com/Hwi0228/maptrans.git"
```

This release uses PaddleOCR 3.x with PaddlePaddle 3.2.0. PaddleOCR 3.x is not API-compatible with 2.x, so both the dependency versions and OCR adapter are updated together.

Run without activating a virtual environment:

```powershell
py -m maptrans --help
py -m maptrans run .\input.pdf -o .\translated.pdf
```

If you prefer downloading the source archive from the CLI:

```powershell
Invoke-WebRequest https://github.com/Hwi0228/maptrans/archive/refs/heads/main.zip -OutFile MapTrans.zip
Expand-Archive .\MapTrans.zip -DestinationPath .\MapTrans
py -m pip install --user --upgrade ".\MapTrans\maptrans-main[ocr,local-translation]"
```

`--user` installs packages for the current Windows user. It does not create or activate a venv. Use the same `py` launcher for installation and execution.

## Translation engines

- **Hybrid (default):** tries local Argos Translate first, then Google Cloud Translation if credentials are configured.
- **Local:** Argos Translate Japanese-to-Korean package.
- **Cloud:** Google Cloud Translation; requires credentials in `GOOGLE_APPLICATION_CREDENTIALS` and may incur charges.

Argos language data may need to be installed separately. The Japanese-to-Korean package must be available for local translation.

## Commands

```powershell
py -m maptrans run .\input.pdf -o .\translated.pdf
py -m maptrans ocr .\input.pdf -o .\ocr.json
py -m maptrans translate .\ocr.json -o .\translations.json --engine hybrid
py -m maptrans build .\input.pdf .\translations.json -o .\translated.pdf
py -m maptrans review .\translations.json
```

## Notes

- OCR uses PaddleOCR Japanese.
- PDF pages are rasterized, recognized text areas are inpainted, and Korean text is drawn into those areas.
- Complex backgrounds and text overlapping map lines can be damaged; inspect the output manually.
- PaddlePaddle wheels are platform- and Python-version-specific. If the pinned 3.2.0 wheel is unavailable for your Python version, use a supported Python version before installing.
