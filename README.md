# MapTrans

Japanese-to-Korean PDF map/document translation CLI.

## Install (Windows PowerShell, no venv)

Python 3.10+ and pip are required. Install directly from GitHub into your user-level Python packages:

```powershell
py -m pip install --user --upgrade "maptrans[ocr] @ git+https://github.com/Hwi0228/maptrans.git"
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
py -m pip install --user --upgrade ".\MapTrans\maptrans-main[ocr]"
```

`--user` installs packages for the current Windows user. It does not create or activate a venv. Use the same `py` launcher for installation and execution.

## DeepL API (default)

MapTrans uses the DeepL API Free endpoint by default. Set your API key in the `DEEPL_AUTH_KEY` environment variable. Do not put the key in source code or commit it to Git.

For the current PowerShell session:

```powershell
$env:DEEPL_AUTH_KEY = "YOUR_DEEPL_API_KEY"
```

To save it for your Windows user account:

```powershell
[Environment]::SetEnvironmentVariable("DEEPL_AUTH_KEY", "YOUR_DEEPL_API_KEY", "User")
$env:DEEPL_AUTH_KEY = [Environment]::GetEnvironmentVariable("DEEPL_AUTH_KEY", "User")
```

DeepL translation is sent in batches of up to 50 OCR regions per request, rather than making one request per region. This reduces request overhead for map pages with many labels.

## Translation engines

- **DeepL (default):** Japanese (`JA`) to Korean (`KO`) through DeepL API Free. Requires `DEEPL_AUTH_KEY`.
- **Hybrid:** uses DeepL when `DEEPL_AUTH_KEY` is set; otherwise tries local Argos Translate.
- **Local:** Argos Translate Japanese-to-Korean model; install the optional extra with `py -m pip install --user "argostranslate>=1.9"` and install a compatible ja-to-ko model separately.

The DeepL API account has its own usage quota and rate limits. MapTrans reports authentication, quota, rate-limit, and connection errors without silently switching translation providers.

## Commands

```powershell
py -m maptrans run .\input.pdf -o .\translated.pdf
py -m maptrans run .\input.pdf -o .\translated.pdf --engine deepl
py -m maptrans translate .\ocr.json -o .\translations.json --engine deepl
py -m maptrans translate .\ocr.json -o .\translations.json --engine local
py -m maptrans ocr .\input.pdf -o .\ocr.json
py -m maptrans build .\input.pdf .\translations.json -o .\translated.pdf
py -m maptrans review .\translations.json
```

## Notes

- OCR uses PaddleOCR Japanese.
- PDF pages are rasterized, recognized text areas are inpainted, and Korean text is drawn into those areas.
- Complex backgrounds and text overlapping map lines can be damaged; inspect the output manually.
- PaddlePaddle wheels are platform- and Python-version-specific. If the pinned 3.2.0 wheel is unavailable for your Python version, use a supported Python version before installing.
