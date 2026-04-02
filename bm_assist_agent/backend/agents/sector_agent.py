"""업종 분석 에이전트 - KOSIS 경제지표 분석"""

import os
from langchain_upstage import ChatUpstage
from dotenv import load_dotenv
from backend.tools.kosis_tool import get_industry_index, get_industry_production_index, format_kosis_table

load_dotenv()

llm = ChatUpstage(
    model="solar-pro3-preview",
    api_key=os.getenv("UPSTAGE_API_KEY", ""),
)

SECTOR_ANALYSIS_PROMPT = """당신은 은행 기업금융 전문 산업 애널리스트입니다.
아래 업종 경제지표 데이터를 분석하여 해당 업종의 현황과 전망을 평가해주세요.

분석 항목:
1. 업종 경제지표 현황 요약
2. 최근 추세 분석 (성장/정체/하락)
3. 향후 전망 및 은행 여신 관점에서의 시사점

마크다운 표를 활용하여 정리해주세요.
"""

INDUSTRY_NAME_MAP = {
    "26": "제조업", "C": "제조업",
    "41": "건설업", "F": "건설업",
    "45": "도매업", "46": "도매업", "G": "도매업",
    "47": "소매업",
    "49": "운수업", "H": "운수업",
    "58": "정보통신업", "61": "정보통신업", "62": "정보통신업", "J": "정보통신업",
}


def analyze_sector(company_info: dict) -> dict:
    """업종 경제지표 분석 수행"""
    industry_name = company_info.get("industry_name", "")
    industry_code = company_info.get("industry_code", "")

    if not industry_name and industry_code:
        code_prefix = industry_code[:2] if len(industry_code) >= 2 else industry_code
        industry_name = INDUSTRY_NAME_MAP.get(code_prefix, "제조업")

    if not industry_name:
        industry_name = "제조업"

    index_data = get_industry_index(industry_name)
    production_data = get_industry_production_index(industry_code)

    index_table = format_kosis_table(index_data)
    production_table = format_kosis_table(production_data)

    data_summary = f"""
업종명: {industry_name}
업종코드: {industry_code}

[업종 경제지표]
{index_table}

[산업생산지수]
{production_table}
"""

    try:
        response = llm.invoke([
            {"role": "system", "content": SECTOR_ANALYSIS_PROMPT},
            {"role": "user", "content": data_summary},
        ])
        analysis = response.content
    except Exception as e:
        print(f"[SectorAgent] LLM error: {e}")
        analysis = f"업종 분석 중 오류가 발생했습니다: {e}"

    return {
        "success": True,
        "industry_name": industry_name,
        "industry_code": industry_code,
        "analysis": analysis,
        "index_table": index_table,
        "production_table": production_table,
    }
