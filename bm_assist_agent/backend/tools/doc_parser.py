"""문서 파싱 도구 - PDF/이미지에서 텍스트 추출

PDF: PyPDF2로 텍스트 추출
이미지: Upstage Document Parse API로 OCR
"""

import os
import requests
from dotenv import load_dotenv

load_dotenv()

UPSTAGE_API_KEY = os.getenv("UPSTAGE_API_KEY", "")
DOCUMENT_PARSE_URL = "https://api.upstage.ai/v1/document-digitization"


def extract_text_from_pdf(file_bytes: bytes) -> str:
    """PDF 파일에서 텍스트 추출 (PyPDF2)"""
    try:
        from PyPDF2 import PdfReader
        import io
        reader = PdfReader(io.BytesIO(file_bytes))
        pages = []
        for page in reader.pages:
            text = page.extract_text()
            if text:
                pages.append(text.strip())
        return "\n\n".join(pages)
    except Exception as e:
        print(f"[DocParser] PDF extraction error: {e}")
        return ""


def extract_text_from_image(file_bytes: bytes, filename: str = "image.png") -> str:
    """이미지에서 텍스트 추출 (Upstage Document Parse API)"""
    if not UPSTAGE_API_KEY:
        print("[DocParser] UPSTAGE_API_KEY not set")
        return ""

    try:
        headers = {"Authorization": f"Bearer {UPSTAGE_API_KEY}"}
        files = {"document": (filename, file_bytes)}
        data = {"model": "document-parse"}

        resp = requests.post(
            DOCUMENT_PARSE_URL,
            headers=headers,
            files=files,
            data=data,
            timeout=60,
        )

        if resp.status_code == 200:
            result = resp.json()
            elements = result.get("elements", [])
            texts = []
            for el in elements:
                text = el.get("text", "")
                if text:
                    texts.append(text)
            return "\n".join(texts)
        else:
            print(f"[DocParser] Upstage API error: {resp.status_code} {resp.text[:200]}")
            return ""

    except Exception as e:
        print(f"[DocParser] Image extraction error: {e}")
        return ""


def parse_document(file_bytes: bytes, filename: str) -> str:
    """파일 확장자에 따라 적절한 파서 호출"""
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if ext == "pdf":
        text = extract_text_from_pdf(file_bytes)
        if not text:
            text = extract_text_from_image(file_bytes, filename)
        return text
    elif ext in ("png", "jpg", "jpeg", "gif", "webp", "bmp", "tiff"):
        return extract_text_from_image(file_bytes, filename)
    else:
        return ""


def chunk_text(text: str, chunk_size: int = 1000, overlap: int = 200) -> list[str]:
    """텍스트를 지정 크기의 청크로 분할"""
    if not text:
        return []

    chunks = []
    start = 0
    while start < len(text):
        end = start + chunk_size
        chunk = text[start:end]
        if chunk.strip():
            chunks.append(chunk.strip())
        start = end - overlap

    return chunks
