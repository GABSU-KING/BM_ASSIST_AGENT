"""FastAPI 서버 - BM Assist Agent 백엔드"""

import os
import sys
from pathlib import Path

project_root = str(Path(__file__).parent.parent)
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from dotenv import load_dotenv

load_dotenv()

from backend.graph import run_agent, run_lookup, run_analysis

app = FastAPI(
    title="BM Assist Agent",
    description="은행 기업금융 BM 보조 에이전틱 AI 시스템",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

frontend_path = Path(__file__).parent.parent / "frontend"
app.mount("/static", StaticFiles(directory=str(frontend_path)), name="static")


class ChatRequest(BaseModel):
    message: str
    company_override: dict | None = None


class LookupRequest(BaseModel):
    message: str


class AnalyzeRequest(BaseModel):
    message: str
    intent: str
    company_info: dict


class ChatResponse(BaseModel):
    response: str
    intent: str
    company_info: dict
    agent_path: list[str]
    need_company_input: bool
    financial_result: dict
    sector_result: dict
    opinion_result: dict
    news_result: dict


@app.get("/")
async def root():
    return FileResponse(str(frontend_path / "index.html"))


@app.post("/lookup")
async def lookup(request: LookupRequest):
    """빠른 조회: intent 분류 + company 정보 추출만 수행"""
    result = run_lookup(user_message=request.message)
    return result


@app.post("/analyze", response_model=ChatResponse)
async def analyze(request: AnalyzeRequest):
    """분석 실행: 이미 lookup된 intent/company_info를 받아 분석만 수행"""
    result = run_analysis(
        user_message=request.message,
        intent=request.intent,
        company_info=request.company_info,
    )
    return ChatResponse(
        response=result.get("response", ""),
        intent=result.get("intent", ""),
        company_info=result.get("company_info", {}),
        agent_path=result.get("agent_path", []),
        need_company_input=result.get("need_company_input", False),
        financial_result=result.get("financial_result", {}),
        sector_result=result.get("sector_result", {}),
        opinion_result=result.get("opinion_result", {}),
        news_result=result.get("news_result", {}),
    )


@app.post("/chat", response_model=ChatResponse)
async def chat(request: ChatRequest):
    """메인 채팅 엔드포인트 (전체 파이프라인)"""
    result = run_agent(
        user_message=request.message,
        company_override=request.company_override,
    )

    return ChatResponse(
        response=result.get("response", ""),
        intent=result.get("intent", ""),
        company_info=result.get("company_info", {}),
        agent_path=result.get("agent_path", []),
        need_company_input=result.get("need_company_input", False),
        financial_result=result.get("financial_result", {}),
        sector_result=result.get("sector_result", {}),
        opinion_result=result.get("opinion_result", {}),
        news_result=result.get("news_result", {}),
    )


class BizStatusRequest(BaseModel):
    biz_number: str


@app.post("/biz-status")
async def biz_status(request: BizStatusRequest):
    """사업자등록번호로 휴폐업 상태 조회"""
    from backend.tools.biz_status_tool import check_biz_status
    result = check_biz_status(request.biz_number)
    return result


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "BM Assist Agent"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backend.main:app", host="0.0.0.0", port=8000, reload=True)
