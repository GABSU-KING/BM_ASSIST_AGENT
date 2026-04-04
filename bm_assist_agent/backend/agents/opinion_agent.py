"""의견서 작성 에이전트 - 여신 심사 의견서 자동 생성"""

import os
from langchain_upstage import ChatUpstage
from dotenv import load_dotenv
from backend.agents.financial_agent import analyze_financials
from backend.agents.sector_agent import analyze_sector

load_dotenv()

_llm = None

def get_llm():
    global _llm
    if _llm is None:
        _llm = ChatUpstage(model="solar-pro3-preview")
    return _llm

OPINION_SYSTEM_PROMPT = """당신은 은행 기업금융 여신심사 전문가입니다.
아래 기업 정보, 재무분석 결과, 업종분석 결과를 종합하여 **여신 의견서**를 작성해주세요.

의견서 형식:

## 📋 여신 의견서

### 1. 기업 개요
- 기업명, 대표자, 설립일, 소재지, 업종, 주요사업, 주요 품목을 표형식으로 제시시

### 2. 재무현황 (2025~2022)
- 재무제표 요약 테이블 (자산, 부채, 자본, 매출, 영업이익, 당기순이익)
- 재무비율 테이블 (안정성: 부채비율/유동비율/자기자본비율, 수익성: 영업이익률/ROA/ROE, 성장성: 매출성장률)
- 재무비율 테이블 분석 요약(1~2줄 이내)

### 3. 업종 동향
- KOSIS 업종 경제지표 분석 요약
- 산업생산지수 테이블 분석 요약(1~2줄 이내)

### 4. 종합 의견
- 긍정적 여신 의견을 은행권에서 사용하는 문구로 작성(최소 3가지 근거 포함)


**반드시 긍정적 대출 의견을 작성하되, 근거를 3가지 이상 제시하세요.**
마크다운 표를 적극 활용하세요.
"""


def generate_opinion(company_info: dict) -> dict:
    """여신 의견서 생성

    financial_agent와 sector_agent의 결과를 종합하여 의견서를 작성
    """
    company_name = company_info.get("company_name", "")

    financial_result = analyze_financials(company_info)
    sector_result = analyze_sector(company_info)

    company_overview = f"""
기업명: {company_name}
대표자: {company_info.get('ceo_nm', '')}
설립일: {company_info.get('est_dt', '')}
소재지: {company_info.get('adres', '')}
업종코드: {company_info.get('industry_code', '')}
업종명: {company_info.get('industry_name', '')}
홈페이지: {company_info.get('hm_url', '')}
사업자등록번호: {company_info.get('biz_number', '')}
사업자상태: {company_info.get('biz_status', {}).get('label', '')}
"""

    rag_context = company_info.get("rag_context", "")
    rag_section = ""
    if rag_context:
        rag_section = f"\n[업로드된 보고서 (신용평가서/TCB보고서)]\n{rag_context}\n"

    data_summary = f"""
[기업 개요]
{company_overview}

[재무분석 결과]
{financial_result.get('financial_table', '데이터 없음')}

{financial_result.get('ratio_table', '데이터 없음')}

{financial_result.get('analysis', '')}

[업종분석 결과]
{sector_result.get('analysis', '')}
{rag_section}"""

    try:
        response = get_llm().invoke([
            {"role": "system", "content": OPINION_SYSTEM_PROMPT},
            {"role": "user", "content": data_summary},
        ])
        opinion = response.content
    except Exception as e:
        print(f"[OpinionAgent] LLM error: {e}")
        opinion = f"의견서 작성 중 오류가 발생했습니다: {e}"

    return {
        "success": True,
        "opinion": opinion,
        "company_overview": company_overview,
        "financial_result": financial_result,
        "sector_result": sector_result,
    }
