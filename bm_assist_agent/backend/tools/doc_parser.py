"""문서 파싱 도구 - PDF/이미지에서 텍스트 추출

PDF/이미지 모두 Upstage Document Parse API를 우선 사용 (OCR 강제).
PyPDF2는 Upstage API 실패 시 최후 폴백으로만 사용.
추출된 텍스트는 섹션 단위로 스마트 청킹.
"""

import os
import re
import requests
from dotenv import load_dotenv

load_dotenv()

DOCUMENT_PARSE_URL = "https://api.upstage.ai/v1/document-digitization"


def _get_upstage_key() -> str:
    return os.getenv("UPSTAGE_API_KEY", "")


def extract_text_via_upstage(file_bytes: bytes, filename: str) -> str:
    """Upstage Document Parse API로 텍스트/표 추출 (OCR 포함).

    응답의 content.markdown → content.text 순으로 우선 사용.
    elements[].text는 보조 수단으로만 활용.
    """
    api_key = _get_upstage_key()
    if not api_key:
        print("[DocParser] UPSTAGE_API_KEY not set")
        return ""

    try:
        headers = {"Authorization": f"Bearer {api_key}"}
        files = {"document": (filename, file_bytes)}
        data = {
            "model": "document-parse",
            "output_formats": '["text", "markdown"]',
            "ocr": "force",
        }

        resp = requests.post(
            DOCUMENT_PARSE_URL,
            headers=headers,
            files=files,
            data=data,
            timeout=120,
        )

        if resp.status_code != 200:
            print(f"[DocParser] Upstage API error: {resp.status_code} {resp.text[:200]}")
            return ""

        result = resp.json()

        # 1순위: content.markdown (테이블 구조 보존)
        content = result.get("content", {})
        markdown_text = content.get("markdown", "").strip()
        if markdown_text:
            print(f"[DocParser] Upstage markdown extracted: {len(markdown_text)} chars")
            return markdown_text

        # 2순위: content.text
        plain_text = content.get("text", "").strip()
        if plain_text:
            print(f"[DocParser] Upstage plain text extracted: {len(plain_text)} chars")
            return plain_text

        # 3순위: elements 순회 (구버전 API 호환)
        elements = result.get("elements", [])
        parts = []
        for el in elements:
            t = el.get("text", "").strip()
            if t:
                parts.append(t)
        if parts:
            combined = "\n".join(parts)
            print(f"[DocParser] Upstage elements extracted: {len(combined)} chars")
            return combined

        print("[DocParser] Upstage: no extractable text found")
        return ""

    except Exception as e:
        print(f"[DocParser] Upstage extraction error: {e}")
        return ""


def extract_text_from_pdf_pypdf2(file_bytes: bytes) -> str:
    """PyPDF2 폴백 - 디지털 PDF 전용 (스캔 PDF는 빈 문자열 반환)."""
    try:
        from PyPDF2 import PdfReader
        import io
        reader = PdfReader(io.BytesIO(file_bytes))
        pages = []
        for page in reader.pages:
            text = page.extract_text()
            if text and text.strip():
                pages.append(text.strip())
        return "\n\n".join(pages)
    except Exception as e:
        print(f"[DocParser] PyPDF2 error: {e}")
        return ""


def parse_document(file_bytes: bytes, filename: str) -> str:
    """파일 확장자에 따라 최적 파서 호출.

    PDF: Upstage API (OCR 강제) → PyPDF2 폴백
    이미지: Upstage API
    """
    ext = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""

    if ext == "pdf":
        # Upstage API 우선 (OCR 강제로 스캔/디지털 모두 처리)
        text = extract_text_via_upstage(file_bytes, filename)
        if not text:
            # 폴백: PyPDF2 (디지털 PDF용)
            print("[DocParser] Falling back to PyPDF2")
            text = extract_text_from_pdf_pypdf2(file_bytes)
        return text

    elif ext in ("png", "jpg", "jpeg", "gif", "webp", "bmp", "tiff"):
        return extract_text_via_upstage(file_bytes, filename)

    else:
        return ""


def chunk_text(text: str, chunk_size: int = 1500, overlap: int = 200) -> list[str]:
    """텍스트를 섹션·단락 경계를 지키며 청킹.

    마크다운 헤더(#) 또는 빈 줄을 기준으로 분리한 뒤,
    청크 크기 한도를 넘으면 추가 분할.
    """
    if not text:
        return []

    # 섹션 단위 분리 (# 헤더 또는 연속 빈 줄)
    sections = re.split(r'\n(?=#{1,3} |\n)', text)
    sections = [s.strip() for s in sections if s.strip()]

    chunks = []
    current = ""

    for section in sections:
        # 섹션이 청크 크기보다 크면 강제 분할
        if len(section) > chunk_size:
            if current:
                chunks.append(current.strip())
                current = ""
            # 단락 단위 분할
            paragraphs = re.split(r'\n{2,}', section)
            para_buf = ""
            for para in paragraphs:
                if len(para_buf) + len(para) + 2 > chunk_size:
                    if para_buf:
                        chunks.append(para_buf.strip())
                    para_buf = para
                else:
                    para_buf = (para_buf + "\n\n" + para).strip() if para_buf else para
            if para_buf:
                current = para_buf
            continue

        # 현재 청크에 섹션 추가 가능 여부 확인
        if len(current) + len(section) + 2 <= chunk_size:
            current = (current + "\n\n" + section).strip() if current else section
        else:
            if current:
                chunks.append(current.strip())
            # 오버랩: 이전 청크 끝부분 포함
            tail = current[-overlap:].strip() if current and overlap > 0 else ""
            current = (tail + "\n\n" + section).strip() if tail else section

    if current.strip():
        chunks.append(current.strip())

    print(f"[DocParser] Chunked into {len(chunks)} chunks (chunk_size={chunk_size})")
    return chunks
