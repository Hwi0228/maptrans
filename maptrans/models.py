from pydantic import BaseModel, Field
from typing import List, Optional

class TextRegion(BaseModel):
    id: int
    text: str
    translation: str = ""
    bbox: List[float] = Field(description="[x0, y0, x1, y1] in rendered-page pixels")
    confidence: Optional[float] = None
    source_lang: str = "ja"
    target_lang: str = "ko"

class OCRDocument(BaseModel):
    source_file: str
    dpi: int = 220
    page_width: int
    page_height: int
    pages: List[List[TextRegion]]
