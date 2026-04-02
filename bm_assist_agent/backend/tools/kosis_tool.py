"""KOSIS 통계청 API 도구 - 업종별 경제지표 조회"""

import os
import requests
from dotenv import load_dotenv

load_dotenv()

KOSIS_API_KEY = os.getenv("KOSIS_API_KEY", "")
KOSIS_BASE_URL = "https://kosis.kr/openapi/Param/statisticsParameterData.do"


INDUSTRY_TABLE_MAP = {
    "제조업": "DT_1B002",
    "건설업": "DT_1F002",
    "도매업": "DT_1H002",
    "소매업": "DT_1I002",
    "서비스업": "DT_1J002",
    "운수업": "DT_1K002",
    "정보통신업": "DT_1L002",
}


def get_industry_index(industry_name: str, start_year: str = "2022", end_year: str = "2024") -> list[dict]:
    """업종별 경제지표 조회 (KOSIS)"""

    org_id = "301"
    tbl_id = INDUSTRY_TABLE_MAP.get(industry_name, "DT_1B002")

    params = {
        "method": "getList",
        "apiKey": KOSIS_API_KEY,
        "itmId": "T10+",
        "objL1": "ALL",
        "objL2": "",
        "objL3": "",
        "objL4": "",
        "objL5": "",
        "objL6": "",
        "objL7": "",
        "objL8": "",
        "format": "json",
        "jsonVD": "Y",
        "prdSe": "Y",
        "startPrdDe": start_year,
        "endPrdDe": end_year,
        "orgId": org_id,
        "tblId": tbl_id,
    }

    try:
        resp = requests.get(KOSIS_BASE_URL, params=params, timeout=15)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list):
                results = []
                for item in data[:30]:
                    results.append({
                        "분류": item.get("C1_NM", ""),
                        "항목": item.get("ITM_NM", ""),
                        "시점": item.get("PRD_DE", ""),
                        "값": item.get("DT", ""),
                        "단위": item.get("UNIT_NM", ""),
                    })
                return results
    except Exception as e:
        print(f"[KOSIS] get_industry_index error: {e}")

    return []


def get_industry_production_index(industry_code: str = "", start_year: str = "2022", end_year: str = "2024") -> list[dict]:
    """산업생산지수 조회"""
    params = {
        "method": "getList",
        "apiKey": KOSIS_API_KEY,
        "itmId": "T01",
        "objL1": industry_code if industry_code else "ALL",
        "format": "json",
        "jsonVD": "Y",
        "prdSe": "Y",
        "startPrdDe": start_year,
        "endPrdDe": end_year,
        "orgId": "101",
        "tblId": "DT_1JH20151",
    }

    try:
        resp = requests.get(KOSIS_BASE_URL, params=params, timeout=15)
        if resp.status_code == 200:
            data = resp.json()
            if isinstance(data, list):
                results = []
                for item in data[:20]:
                    results.append({
                        "산업분류": item.get("C1_NM", ""),
                        "시점": item.get("PRD_DE", ""),
                        "생산지수": item.get("DT", ""),
                        "단위": item.get("UNIT_NM", ""),
                    })
                return results
    except Exception as e:
        print(f"[KOSIS] get_industry_production_index error: {e}")

    return []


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
