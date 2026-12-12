import json
import os
from functools import lru_cache
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from .models import OCRDocument


DEEPL_API_URL = "https://api-free.deepl.com/v2/translate"
DEEPL_BATCH_SIZE = 50
DEEPL_MAX_BODY_BYTES = 120 * 1024


class TranslationUnavailable(RuntimeError):
    pass


@lru_cache(maxsize=1)
def _argos_translate(text: str) -> str | None:
    try:
        import argostranslate.translate as at

        return at.translate(text, "ja", "ko")
    except Exception:
        return None


def _deepl_translate_batch(texts: list[str]) -> list[str]:
    auth_key = os.getenv("DEEPL_AUTH_KEY")
    if not auth_key:
        raise TranslationUnavailable(
            "DEEPL_AUTH_KEY is not set. Set your DeepL API Free key as a user environment variable."
        )

    payload = json.dumps(
        {"text": texts, "source_lang": "JA", "target_lang": "KO"},
        ensure_ascii=False,
    ).encode("utf-8")
    request = Request(
        DEEPL_API_URL,
        data=payload,
        headers={
            "Authorization": f"DeepL-Auth-Key {auth_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )

    try:
        with urlopen(request, timeout=60) as response:
            result = json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        detail = exc.read().decode("utf-8", errors="replace")
        if exc.code == 456:
            message = "DeepL translation quota exceeded."
        elif exc.code in (401, 403):
            message = "DeepL rejected the API key. Check that it is valid and belongs to an API plan."
        elif exc.code == 429:
            message = "DeepL rate limit reached. Wait briefly and retry."
        else:
            message = f"DeepL API returned HTTP {exc.code}: {detail[:500]}"
        raise TranslationUnavailable(message) from exc
    except URLError as exc:
        raise TranslationUnavailable(f"Could not connect to DeepL: {exc.reason}") from exc
    except (TimeoutError, json.JSONDecodeError) as exc:
        raise TranslationUnavailable(f"DeepL request failed: {exc}") from exc

    translations = result.get("translations") if isinstance(result, dict) else None
    if not isinstance(translations, list) or len(translations) != len(texts):
        raise TranslationUnavailable("DeepL returned an unexpected translation response.")

    try:
        return [item["text"] for item in translations]
    except (KeyError, TypeError) as exc:
        raise TranslationUnavailable("DeepL response did not contain translated text.") from exc


def _deepl_translate_many(texts: list[str]) -> list[str]:
    """Translate OCR regions in batches to avoid one HTTP request per region."""
    results = list(texts)
    batch: list[str] = []
    batch_indices: list[int] = []

    def send_batch() -> None:
        if not batch:
            return
        translated = _deepl_translate_batch(batch)
        for index, value in zip(batch_indices, translated):
            results[index] = value
        batch.clear()
        batch_indices.clear()

    for index, text in enumerate(texts):
        if not text.strip():
            continue

        candidate = batch + [text]
        candidate_body = json.dumps(
            {"text": candidate, "source_lang": "JA", "target_lang": "KO"},
            ensure_ascii=False,
        ).encode("utf-8")
        if len(candidate) > DEEPL_BATCH_SIZE or len(candidate_body) > DEEPL_MAX_BODY_BYTES:
            send_batch()
            single_body = json.dumps(
                {"text": [text], "source_lang": "JA", "target_lang": "KO"},
                ensure_ascii=False,
            ).encode("utf-8")
            if len(single_body) > DEEPL_MAX_BODY_BYTES:
                raise TranslationUnavailable("An OCR text region is too large for a DeepL request.")

        batch.append(text)
        batch_indices.append(index)

    send_batch()
    return results


def translate_text(text: str, engine: str = "deepl") -> str:
    if not text.strip():
        return text
    if engine == "local":
        result = _argos_translate(text)
        if result:
            return result
        raise TranslationUnavailable(
            "Argos Translate ja->ko model is unavailable. Install Argos and its Japanese-Korean package."
        )
    if engine in ("deepl", "hybrid"):
        if engine == "hybrid" and not os.getenv("DEEPL_AUTH_KEY"):
            result = _argos_translate(text)
            if result:
                return result
            raise TranslationUnavailable(
                "DeepL is not configured and no Argos ja->ko model is available. Set DEEPL_AUTH_KEY or install the Argos model."
            )
        return _deepl_translate_batch([text])[0]
    raise TranslationUnavailable(f"Unknown translation engine: {engine}. Use 'deepl', 'hybrid', or 'local'.")


def translate_document(doc: OCRDocument, engine: str = "deepl") -> OCRDocument:
    regions = [region for page in doc.pages for region in page]
    if engine == "local" or (engine == "hybrid" and not os.getenv("DEEPL_AUTH_KEY")):
        for region in regions:
            region.translation = translate_text(region.text, "local")
        return doc
    if engine not in ("deepl", "hybrid"):
        raise TranslationUnavailable(f"Unknown translation engine: {engine}. Use 'deepl', 'hybrid', or 'local'.")

    translations = _deepl_translate_many([region.text for region in regions])
    for region, translation in zip(regions, translations):
        region.translation = translation
    return doc
