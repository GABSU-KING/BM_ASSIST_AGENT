"""KOSIS 통계청 API 도구 - 업종별 경제지표 조회

사용 테이블:
- DT_1JH20201: 전산업생산지수(원지수) - orgId=101
- DT_1KC2020: 산업별 서비스업생산지수(2020=100) - orgId=101, C1이 KSIC 대분류 코드
- DT_1K41003: 소매업태별 판매액 - orgId=101
"""

import os
import requests
from datetime import date
from dotenv import load_dotenv

load_dotenv()

KOSIS_BASE_URL = "https://kosis.kr/openapi/Param/statisticsParameterData.do"


def _get_kosis_api_key() -> str:
    return os.getenv("KOSIS_API_KEY", "")


def _get_date_range() -> tuple[str, str]:
    """최근 24개월 날짜 범위 반환 (YYYYMM 형식)"""
    today = date.today()
    end_month = today.month - 2
    end_year = today.year
    if end_month <= 0:
        end_month += 12
        end_year -= 1
    start_year = end_year - 2
    start_month = end_month
    return f"{start_year}{start_month:02d}", f"{end_year}{end_month:02d}"


# KSIC 대분류 → 전산업생산지수(DT_1JH20201) C1 코드 매핑
KSIC_TO_INDUSTRY_C1 = {
    "C": "1B",  # 광공업
    "B": "1B",  # 광업 → 광공업
    "F": "1D",  # 건설업
    "G": "1C",  # 도소매 → 서비스업
    "H": "1C",  # 운수 → 서비스업
    "I": "1C",  # 숙박음식 → 서비스업
    "J": "1C",  # 정보통신 → 서비스업
    "K": "1C",  # 금융보험 → 서비스업
    "L": "1C",  # 부동산 → 서비스업
    "M": "1C",  # 전문과학기술 → 서비스업
    "N": "1C",  # 사업시설 → 서비스업
    "P": "1C",  # 교육 → 서비스업
    "Q": "1C",  # 보건복지 → 서비스업
    "R": "1C",  # 예술여가 → 서비스업
    "S": "1C",  # 기타서비스 → 서비스업
}


def get_industry_production_index(major_code: str = "", start_year: str = "", end_year: str = "") -> list[dict]:
    """전산업생산지수 조회 (DT_1JH20201)
    
    Args:
        major_code: KSIC 대분류 코드 (A~S). 빈 문자열이면 전산업 조회.
        start_year: YYYYMM 형식 시작일. 비어있으면 최근 24개월 자동 계산.
        end_year: YYYYMM 형식 종료일.
    """
    api_key = _get_kosis_api_key()
    if not api_key:
        return []

    if not start_year or not end_year:
        start_year, end_year = _get_date_range()

    target_c1 = KSIC_TO_INDUSTRY_C1.get(major_code.upper(), "") if major_code else ""

    params = {
        "method": "getList",
        "apiKey": api_key,
        "itmId": "T1",
        "objL1": "ALL",
        "format": "json",
        "jsonVD": "Y",
        "prdSe": "M",
        "startPrdDe": start_year,
        "endPrdDe": end_year,
        "orgId": "101",
        "tblId": "DT_1JH20201",
    }

    try:
        resp = requests.get(KOSIS_BASE_URL, params=params, timeout=15)
        if resp.status_code != 200:
            return []

        data = resp.json()
        if not isinstance(data, list):
            print(f"[KOSIS] DT_1JH20201 error: {data}")
            return []

        results = []
        for item in data:
            c1 = item.get("C1", "")
            if target_c1 and c1 != target_c1:
                continue
            if not target_c1 and c1 != "0":
                continue
            results.append({
                "산업분류": item.get("C1_NM", ""),
                "시점": item.get("PRD_DE", ""),
                "생산지수": item.get("DT", ""),
                "단위": item.get("UNIT_NM", ""),
            })

        results.sort(key=lambda x: x["시점"])
        return results

    except Exception as e:
        print(f"[KOSIS] get_industry_production_index error: {e}")
        return []


def get_service_industry_index(major_code: str = "", start_year: str = "", end_year: str = "") -> list[dict]:
    """서비스업생산지수 조회 - KSIC 대분류별 (DT_1KC2020)
    
    Args:
        major_code: KSIC 대분류 코드 (G, H, I, J 등). 빈 문자열이면 총지수(T) 조회.
        start_year: YYYYMM 형식 시작일. 비어있으면 최근 24개월 자동 계산.
        end_year: YYYYMM 형식 종료일.
    """
    api_key = _get_kosis_api_key()
    if not api_key:
        return []

    if not start_year or not end_year:
        start_year, end_year = _get_date_range()

    params = {
        "method": "getList",
        "apiKey": api_key,
        "itmId": "T1",
        "objL1": "ALL",
        "format": "json",
        "jsonVD": "Y",
        "prdSe": "M",
        "startPrdDe": start_year,
        "endPrdDe": end_year,
        "orgId": "101",
        "tblId": "DT_1KC2020",
    }

    try:
        resp = requests.get(KOSIS_BASE_URL, params=params, timeout=15)
        if resp.status_code != 200:
            return []

        data = resp.json()
        if not isinstance(data, list):
            print(f"[KOSIS] DT_1KC2020 error: {data}")
            return []

        target = major_code.upper() if major_code else "T"
        results = []
        for item in data:
            c1 = item.get("C1", "")
            if c1 != target:
                continue
            results.append({
                "업종": item.get("C1_NM", ""),
                "시점": item.get("PRD_DE", ""),
                "생산지수": item.get("DT", ""),
                "단위": item.get("UNIT_NM", ""),
            })

        results.sort(key=lambda x: x["시점"])
        return results

    except Exception as e:
        print(f"[KOSIS] get_service_industry_index error: {e}")
        return []


def get_retail_sales(start_year: str = "", end_year: str = "") -> list[dict]:
    """소매판매액 조회 (DT_1K41003)"""
    api_key = _get_kosis_api_key()
    if not api_key:
        return []

    if not start_year or not end_year:
        start_year, end_year = _get_date_range()

    params = {
        "method": "getList",
        "apiKey": api_key,
        "itmId": "T1",
        "objL1": "ALL",
        "format": "json",
        "jsonVD": "Y",
        "prdSe": "M",
        "startPrdDe": start_year,
        "endPrdDe": end_year,
        "orgId": "101",
        "tblId": "DT_1K41003",
    }

    try:
        resp = requests.get(KOSIS_BASE_URL, params=params, timeout=15)
        if resp.status_code != 200:
            return []

        data = resp.json()
        if not isinstance(data, list):
            return []

        # 주요 3개 업태(대형마트·편의점·무점포) 최근 데이터만 추출
        main_types = {"A2": "대형마트", "A5": "편의점", "A8": "무점포소매"}
        results = []
        for item in data:
            c1 = item.get("C1", "")
            if c1 in main_types:
                results.append({
                    "업태": main_types[c1],
                    "시점": item.get("PRD_DE", ""),
                    "판매액(백만원)": item.get("DT", ""),
                    "단위": item.get("UNIT_NM", ""),
                })

        results.sort(key=lambda x: (x["시점"], x["업태"]))
        return results

    except Exception as e:
        print(f"[KOSIS] get_retail_sales error: {e}")
        return []


def get_industry_data(major_code: str) -> dict:
    """KSIC 대분류 코드에 따라 적절한 KOSIS 지표 조회
    
    Returns:
        dict: {
            "production": list[dict],  # 전산업생산지수
            "service": list[dict],     # 서비스업생산지수 (서비스 업종만)
            "retail": list[dict],      # 소매판매액 (G업종만)
        }
    """
    result = {
        "production": get_industry_production_index(major_code),
        "service": [],
        "retail": [],
    }

    service_codes = {"G", "H", "I", "J", "K", "L", "M", "N", "P", "Q", "R", "S"}
    if major_code.upper() in service_codes:
        result["service"] = get_service_industry_index(major_code)

    if major_code.upper() == "G":
        result["retail"] = get_retail_sales()

    return result


def get_industry_index(industry_name: str, start_year: str = "", end_year: str = "") -> list[dict]:
    """업종명으로 서비스업생산지수 조회 (하위 호환)"""
    name_to_code = {
        "제조업": "C", "건설업": "F", "도매업": "G", "소매업": "G",
        "서비스업": "", "운수업": "H", "정보통신업": "J",
    }
    code = name_to_code.get(industry_name, "")
    return get_service_industry_index(code, start_year, end_year)


def format_kosis_table(data: list[dict]) -> str:
    """KOSIS 데이터를 마크다운 테이블로 변환"""
    if not data:
        return "조회된 업종 경제지표가 없습니다."

    headers = list(data[0].keys())
    table = "| " + " | ".join(headers) + " |\n"
    table += "| " + " | ".join(["---"] * len(headers)) + " |\n"

    for row in data:
        table += "| " + " | ".join(str(row.get(h, "")) for h in headers) + " |\n"

    return table
