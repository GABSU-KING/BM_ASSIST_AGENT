"""재무분석 에이전트 - 단일회사 주요 재무지표 분석 (2023~2025)

분석 순서:
1. 여신심사 관점 핵심포인트
2. 재무제표 요약(표)
3. 재무비율 요약(표)
4. 안정성, 수익성, 성장성 분석(표)
"""

import os
from langchain_upstage import ChatUpstage
from dotenv import load_dotenv
from backend.tools.dart_tool import get_multi_year_financials, calculate_financial_ratios

load_dotenv()

_llm = None

def get_llm():
    global _llm
    if _llm is None:
        _llm = ChatUpstage(model="solar-pro3-preview")
    return _llm

FINANCIAL_ANALYSIS_PROMPT = """당신은 은행 기업금융 여신심사 전문 애널리스트입니다.
아래 재무데이터를 기반으로 정확히 아래 4개 항목만 작성하세요.
데이터가 없는 연도나 항목은 반드시 '데이터 없음'으로 표시하고, 절대로 가짜 데이터를 생성하지 마세요.
재무제표가 없는 연도는 재무비율도 계산할 수 없으므로 '데이터 없음'으로 표시하세요.

## 1. 여신심사 관점 핵심포인트
- 여신(대출) 심사 시 반드시 확인해야 할 핵심 사항을 3~5개 bullet point로 간결하게 작성
- 재무안정성, 상환능력, 수익추세, 리스크 요인 중심

## 2. 재무제표 요약
아래 제공된 재무제표 데이터를 마크다운 표로 그대로 정리 (단위: 백만원)
- 데이터가 없는 연도는 '데이터 없음'으로 표시

## 3. 재무비율 요약
아래 제공된 재무비율 데이터를 마크다운 표로 그대로 정리
- 재무제표가 없는 연도의 비율은 '데이터 없음'으로 표시

## 4. 안정성·수익성·성장성 분석
아래 제공된 카테고리별 데이터를 마크다운 표로 그대로 정리하고, 각 카테고리 아래 1~2줄 해석만 추가

### 안정성 지표
### 수익성 지표
### 성장성 지표

위 4개 항목 외에 종합평가, 주요 시사점, 추가 의견 등 다른 항목은 절대 생성하지 마세요.
"""


def _to_millions(value) -> str:
    """원 단위 → 백만원 단위 문자열 변환 (콤마 포함). None이면 '데이터 없음'."""
    if value is None:
        return "데이터 없음"
    millions = int(value) // 1_000_000
    return f"{millions:,}"


def analyze_financials(company_info: dict) -> dict:
    """기업 재무 분석 수행 (2023~2025 사업보고서 기반)"""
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
    ratio_table = _build_ratio_table(company_name, ratios, financials)
    category_table = _build_category_table(ratios, financials)

    rag_context = company_info.get("rag_context", "")
    rag_section = ""
    if rag_context:
        rag_section = f"\n[업로드된 보고서 참고자료 (신용평가서/TCB보고서)]\n{rag_context}\n"

    data_summary = f"""기업명: {company_name}
분석 기간: 2023년 ~ 2025년 (사업보고서 기준)

[재무제표 데이터 (단위: 백만원)]
{financial_table}

[재무비율 데이터]
{ratio_table}

[카테고리별 분석자료]
{category_table}
{rag_section}"""

    try:
        response = get_llm().invoke([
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
    """재무제표 마크다운 테이블 - 재무상태표 + 포괄손익계산서 (백만원 단위)"""
    years = sorted(financials.keys(), reverse=True)
    if not years:
        return "재무데이터 없음"

    has_any_data = any(
        any(not k.startswith("_") for k in d.keys())
        for d in financials.values()
        if d
    )
    if not has_any_data:
        return "재무데이터 없음 (해당 연도 사업보고서 미공시)"

    bs_accounts = [
        ("【재무상태표】", None),
        ("자산총계", "자산총계"),
        ("유동자산", "유동자산"),
        ("현금및현금성자산", "현금및현금성자산"),
        ("매출채권", "매출채권"),
        ("재고자산", "재고자산"),
        ("비유동자산", "비유동자산"),
        ("부채총계", "부채총계"),
        ("유동부채", "유동부채"),
        ("비유동부채", "비유동부채"),
        ("단기차입금", "단기차입금"),
        ("자본총계", "자본총계"),
        ("이익잉여금", "이익잉여금"),
    ]

    is_accounts = [
        ("【포괄손익계산서】", None),
        ("매출액", "매출액"),
        ("매출원가", "매출원가"),
        ("영업이익", "영업이익"),
        ("당기순이익", "당기순이익"),
    ]

    header = "| 계정과목 | " + " | ".join(f"{y}년" for y in years) + " |"
    separator = "| --- | " + " | ".join(["---:"] * len(years)) + " |"
    rows = [header, separator]

    for label, key in bs_accounts + is_accounts:
        if key is None:
            rows.append(f"| **{label}** | " + " | ".join([""] * len(years)) + " |")
            continue
        vals = []
        for y in years:
            v = financials.get(y, {}).get(key)
            vals.append(_to_millions(v) if v is not None else "데이터 없음")
        rows.append(f"| {label} | " + " | ".join(vals) + " |")

    rows.append(f"\n(단위: 백만원, {company_name} 사업보고서 기준)")
    return "\n".join(rows)


def _build_ratio_table(company_name: str, ratios: dict, financials: dict = None) -> str:
    """재무비율 마크다운 테이블 (재무제표가 없는 연도는 전체 '데이터 없음')"""
    years = sorted(ratios.keys(), reverse=True)
    if not years:
        return "재무비율 데이터 없음"

    def _has_financial_data(year_data: dict) -> bool:
        """실제 재무 데이터(내부 메타키 제외)가 있는지 확인"""
        return bool(year_data) and any(not k.startswith("_") for k in year_data)

    empty_years = set()
    if financials:
        for y in years:
            if not _has_financial_data(financials.get(y, {})):
                empty_years.add(y)

    ratio_order = [
        "부채비율(%)", "유동비율(%)", "자기자본비율(%)",
        "영업이익률(%)", "순이익률(%)", "ROA(%)", "ROE(%)",
        "매출성장률(%)", "순이익성장률(%)",
    ]

    header = f"| 재무비율 | " + " | ".join(f"{y}년" for y in years) + " |"
    separator = "| --- | " + " | ".join(["---:"] * len(years)) + " |"
    rows = [header, separator]

    for rn in ratio_order:
        vals = []
        for y in years:
            if y in empty_years:
                vals.append("데이터 없음")
            else:
                v = ratios.get(y, {}).get(rn)
                vals.append(str(v) if v is not None else "데이터 없음")
        rows.append(f"| {rn} | " + " | ".join(vals) + " |")

    return "\n".join(rows)


def _build_category_table(ratios: dict, financials: dict = None) -> str:
    """안정성/수익성/성장성 카테고리별 분류 테이블 (재무제표 없는 연도 처리)"""
    years = sorted(ratios.keys(), reverse=True)
    if not years:
        return "분류 데이터 없음"

    def _has_financial_data(year_data: dict) -> bool:
        return bool(year_data) and any(not k.startswith("_") for k in year_data)

    empty_years = set()
    if financials:
        for y in years:
            if not _has_financial_data(financials.get(y, {})):
                empty_years.add(y)

    categories = {
        "안정성": ["부채비율(%)", "유동비율(%)", "자기자본비율(%)"],
        "수익성": ["영업이익률(%)", "순이익률(%)", "ROA(%)", "ROE(%)"],
        "성장성": ["매출성장률(%)", "순이익성장률(%)"],
    }

    sections = []
    for cat_name, ratio_keys in categories.items():
        header = f"| {cat_name} 지표 | " + " | ".join(f"{y}년" for y in years) + " |"
        sep = "| --- | " + " | ".join(["---:"] * len(years)) + " |"
        lines = [header, sep]
        for rk in ratio_keys:
            vals = []
            for y in years:
                if y in empty_years:
                    vals.append("데이터 없음")
                else:
                    v = ratios.get(y, {}).get(rk)
                    vals.append(str(v) if v is not None else "데이터 없음")
            lines.append(f"| {rk} | " + " | ".join(vals) + " |")
        sections.append("\n".join(lines))

    return "\n\n".join(sections)
