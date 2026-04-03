"""RAG 문서 저장소 - 기업별 업로드 문서 관리 및 검색

기업명 기준으로 파싱된 텍스트 청크를 저장하고,
분석 시 관련 컨텍스트를 반환한다.

저장 구조: uploads/{company_name}/ 디렉토리에 JSON 파일
"""

import os
import json
import time
from pathlib import Path

UPLOAD_DIR = Path(__file__).parent.parent.parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)


def _company_dir(company_name: str) -> Path:
    safe_name = company_name.replace("/", "_").replace("\\", "_").strip()
    d = UPLOAD_DIR / safe_name
    d.mkdir(exist_ok=True)
    return d


def store_document(company_name: str, filename: str, doc_type: str, chunks: list[str], raw_text: str = "") -> dict:
    """파싱된 문서 청크를 기업 디렉토리에 저장

    Args:
        company_name: 기업명
        filename: 원본 파일명
        doc_type: 문서 유형 ("credit_report" | "tcb_report" | "other")
        chunks: 텍스트 청크 리스트
        raw_text: 전체 원문 텍스트

    Returns:
        dict: {doc_id, filename, doc_type, chunk_count}
    """
    doc_id = f"{doc_type}_{int(time.time())}"
    company_path = _company_dir(company_name)

    doc_meta = {
        "doc_id": doc_id,
        "filename": filename,
        "doc_type": doc_type,
        "chunk_count": len(chunks),
        "chunks": chunks,
        "raw_text": raw_text[:5000],
        "created_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }

    doc_file = company_path / f"{doc_id}.json"
    with open(doc_file, "w", encoding="utf-8") as f:
        json.dump(doc_meta, f, ensure_ascii=False, indent=2)

    print(f"[RAG] Stored doc: {filename} -> {doc_id} ({len(chunks)} chunks)")
    return {
        "doc_id": doc_id,
        "filename": filename,
        "doc_type": doc_type,
        "chunk_count": len(chunks),
    }


def get_documents(company_name: str) -> list[dict]:
    """기업의 저장된 모든 문서 메타 정보 조회"""
    company_path = _company_dir(company_name)
    docs = []
    for f in company_path.glob("*.json"):
        try:
            with open(f, "r", encoding="utf-8") as fp:
                meta = json.load(fp)
                docs.append({
                    "doc_id": meta["doc_id"],
                    "filename": meta["filename"],
                    "doc_type": meta["doc_type"],
                    "chunk_count": meta["chunk_count"],
                    "created_at": meta.get("created_at", ""),
                })
        except Exception:
            continue
    return docs


def get_rag_context(company_name: str, max_chunks: int = 10) -> str:
    """기업의 업로드된 문서에서 RAG 컨텍스트 텍스트를 반환

    모든 저장된 문서의 청크를 합쳐서 반환 (최대 max_chunks개)
    """
    company_path = _company_dir(company_name)
    if not company_path.exists():
        return ""

    all_chunks = []
    doc_type_labels = {
        "credit_report": "신용평가서",
        "tcb_report": "TCB보고서",
        "other": "기타문서",
    }

    for f in sorted(company_path.glob("*.json")):
        try:
            with open(f, "r", encoding="utf-8") as fp:
                meta = json.load(fp)
                doc_label = doc_type_labels.get(meta["doc_type"], "기타문서")
                for chunk in meta.get("chunks", []):
                    all_chunks.append(f"[{doc_label}: {meta['filename']}]\n{chunk}")
        except Exception:
            continue

    if not all_chunks:
        return ""

    selected = all_chunks[:max_chunks]
    return "\n\n---\n\n".join(selected)


def delete_document(company_name: str, doc_id: str) -> bool:
    """특정 문서 삭제"""
    company_path = _company_dir(company_name)
    doc_file = company_path / f"{doc_id}.json"
    if doc_file.exists():
        doc_file.unlink()
        print(f"[RAG] Deleted doc: {doc_id}")
        return True
    return False
