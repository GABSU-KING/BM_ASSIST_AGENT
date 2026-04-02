"""재무분석 에이전트 - 기업 재무제표 분석"""

import os
from langchain_upstage import ChatUpstage
from dotenv import load_dotenv
from backend.tools.dart_tool import get_multi_year_financials, calculate_financial_ratios

load_dotenv()

llm = ChatUpstage(
    model="solar-pro3-preview",
    api_key=os.getenv("UPSTAGE_API_KEY", ""),
)

FINANCIAL_ANALYSIS_PROMPT = """당신은 은행 기업금융 전문 애널리스트입니다.
아래 재무데이터를 분석하여 기업의 재무현황을 평가해주세요.

분석 항목:
1. 재무제표 요약 (자산, 부채, 자본, 매출, 영업이익, 순이익)
2. 재무비율 분석 (안정성, 수익성, 성장성)
3. 종합 평가 및 주요 시사점

마크다운 표 형식을 사용하여 깔끔하게 정리해주세요.
"""


def analyze_financials(company_info: dict) -> dict:
    """기업 재무 분석 수행

    Returns:
        dict: {financials, ratios, analysis, tables}
    """
    corp_code = company_info.get("corp_code", "")
    company_name = company_info.get("company_name", "")

    if not corp_code:
        return {
            "success": False,
            "message": f"'{company_name}'의 DART 기업코드를 찾을 수 없습니다.",
            "analysis": "",
            "financials": {},
            "ratios": {},
        }

    financials = get_multi_year_financials(corp_code)
    ratios = calculate_financial_ratios(financials)

    financial_table = _build_financial_table(company_name, financials)
    ratio_table = _build_ratio_table(company_name, ratios)

    data_summary = f"""
기업명: {company_name}

[재무제표 데이터]
{financial_table}

[재무비율 데이터]
{ratio_table}
"""

    try:
        response = llm.invoke([
            {"role": "system", "content": FINANCIAL_ANALYSIS_PROMPT},
            {"role": "user", "content": data_summary},
        ])
        analysis = response.content
    except Exception as e:
        print(f"[FinancialAgent] LLM error: {e}")
        analysis = f"재무 분석 중 오류가 발생했습니다: {e}"

    return {
        "success": True,
        "analysis": analysis,
        "financials": financials,
        "ratios": ratios,
        "financial_table": financial_table,
        "ratio_table": ratio_table,
    }


def _build_financial_table(company_name: str, financials: dict) -> str:
    """재무제표 마크다운 테이블 생성"""
    years = sorted(financials.keys(), reverse=True)
    if not years:
        return "재무데이터 없음"

    accounts = ["자산총계", "부채총계", "자본총계", "매출액", "영업이익", "당기순이익"]
    header = f"| {company_name} 재무제표 (단위: 원) | " + " | ".join(years) + " |"
    separator = "| --- | " + " | ".join(["---:"] * len(years)) + " |"
    rows = [header, separator]

    for acnt in accounts:
        vals = []
        for y in years:
            v = financials.get(y, {}).get(acnt, 0)
            vals.append(f"{v:,}" if v else "-")
        rows.append(f"| {acnt} | " + " | ".join(vals) + " |")

    return "\n".join(rows)


def _build_ratio_table(company_name: str, ratios: dict) -> str:
    """재무비율 마크다운 테이블 생성"""
    years = sorted(ratios.keys(), reverse=True)
    if not years:
        return "재무비율 데이터 없음"

    all_keys = set()
    for y in years:
        all_keys.update(ratios[y].keys())
    ratio_names = sorted(all_keys)

    header = f"| {company_name} 재무비율 | " + " | ".join(years) + " |"
    separator = "| --- | " + " | ".join(["---:"] * len(years)) + " |"
    rows = [header, separator]

    for rn in ratio_names:
        vals = []
        for y in years:
            v = ratios.get(y, {}).get(rn, "")
            vals.append(str(v) if v != "" else "-")
        rows.append(f"| {rn} | " + " | ".join(vals) + " |")

    return "\n".join(rows)
