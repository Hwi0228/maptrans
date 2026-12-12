import os
from functools import lru_cache
from .models import OCRDocument

class TranslationUnavailable(RuntimeError):
    pass

@lru_cache(maxsize=1)
def _argos_translate(text: str) -> str | None:
    try:
        import argostranslate.translate as at
        return at.translate(text, "ja", "ko")
    except (ImportError, Exception):
        return None

def _google_translate(text: str) -> str | None:
    if not os.getenv("GOOGLE_APPLICATION_CREDENTIALS"):
        return None
    try:
        from google.cloud import translate_v2 as translate
        client = translate.Client()
        result = client.translate(text, source_language="ja", target_language="ko")
        return result["translatedText"]
    except ImportError:
        return None
    except Exception as exc:
        raise TranslationUnavailable(f"Google Cloud Translation failed: {exc}") from exc

def translate_text(text: str, engine: str = "hybrid") -> str:
    if engine in ("hybrid", "local"):
        result = _argos_translate(text)
        if result:
            return result
        if engine == "local":
            raise TranslationUnavailable(
                "Argos Translate ja->ko model is unavailable. Install Argos and its Japanese-Korean package."
            )
    if engine in ("hybrid", "cloud"):
        result = _google_translate(text)
        if result:
            return result
        if engine == "cloud":
            raise TranslationUnavailable(
                "Google Cloud Translation is not configured. Install cloud extra and set GOOGLE_APPLICATION_CREDENTIALS."
            )
    raise TranslationUnavailable(
        "No translation engine is ready. Install an Argos ja->ko model or configure Google Cloud Translation."
    )

def translate_document(doc: OCRDocument, engine: str = "hybrid") -> OCRDocument:
    for page in doc.pages:
        for region in page:
            region.translation = translate_text(region.text, engine)
    return doc
