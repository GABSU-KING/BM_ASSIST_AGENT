"""OpenDART API 도구 - 기업 재무정보 조회"""

import os
import io
import zipfile
import xml.etree.ElementTree as ET
import requests
from dotenv import load_dotenv

load_dotenv()

DART_API_KEY = os.getenv("DART_API_KEY", "")
DART_BASE_URL = "https://opendart.fss.or.kr/api"

_corp_cache: list | None = None


def _load_corp_list() -> list:
    """CORPCODE.xml을 다운로드하여 파싱 (캐싱)"""
    global _corp_cache
    if _corp_cache is not None:
        return _corp_cache

    url = f"{DART_BASE_URL}/corpCode.xml"
    params = {"crtfc_key": DART_API_KEY}
    try:
        resp = requests.get(url, params=params, timeout=30)
        if resp.status_code != 200:
            return []
        corps = []
        with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
            with zf.open("CORPCODE.xml") as f:
                tree = ET.parse(f)
                root = tree.getroot()
                for corp in root.findall("list"):
                    name_el = corp.find("corp_name")
                    if name_el is None or not name_el.text:
                        continue
                    sc_el = corp.find("stock_code")
                    stock_code = (sc_el.text or "").strip() if sc_el is not None else ""
                    corps.append({
                        "corp_code": corp.find("corp_code").text,
                        "corp_name": name_el.text.strip(),
                        "stock_code": stock_code,
                    })
        _corp_cache = corps
        print(f"[DART] corp list loaded: {len(corps)} entries")
    except Exception as e:
        print(f"[DART] _load_corp_list error: {e}")
        return []
    return _corp_cache


def search_company(company_name: str) -> dict | None:
    """DART에서 기업명으로 고유번호 검색 (단일 최적 결과)
    우선순위: 정확일치 > 상장사 부분일치 > 첫 번째 부분일치
    """
    corps = _load_corp_list()
    exact_match = None
    stock_match = None
    first_match = None

    for entry in corps:
        if company_name in entry["corp_name"]:
            if entry["corp_name"] == company_name:
                exact_match = entry
                break
            if entry["stock_code"] and not stock_match:
                stock_match = entry
            if not first_match:
                first_match = entry

    result = exact_match or stock_match or first_match
    if result:
        print(f"[DART] search_company '{company_name}' -> {result['corp_name']} ({result['corp_code']})")
    return result


def search_company_candidates(company_name: str, max_results: int = 10) -> list[dict]:
    """DART에서 기업명 부분일치 후보 목록 반환
    정확일치를 최상위, 상장사를 우선 정렬
    """
    corps = _load_corp_list()
    candidates = []

    for entry in corps:
        if company_name in entry["corp_name"]:
            candidates.append(entry)

    def sort_key(c):
        is_exact = 0 if c["corp_name"] == company_name else 1
        is_listed = 0 if c["stock_code"] else 1
        name_len = len(c["corp_name"])
        return (is_exact, is_listed, name_len)

    candidates.sort(key=sort_key)
    return candidates[:max_results]


def get_company_overview(corp_code: str) -> dict:
    """기업 개황 조회"""
    url = f"{DART_BASE_URL}/company.json"
    params = {"crtfc_key": DART_API_KEY, "corp_code": corp_code}

    try:
        resp = requests.get(url, params=params, timeout=15)
        data = resp.json()
        if data.get("status") == "000":
            return {
                "corp_name": data.get("corp_name", ""),
                "corp_name_eng": data.get("corp_name_eng", ""),
                "ceo_nm": data.get("ceo_nm", ""),
                "corp_cls": data.get("corp_cls", ""),
                "bizr_no": data.get("bizr_no", ""),
                "induty_code": data.get("induty_code", ""),
                "est_dt": data.get("est_dt", ""),
                "adres": data.get("adres", ""),
                "hm_url": data.get("hm_url", ""),
                "acc_mt": data.get("acc_mt", ""),
            }
    except Exception as e:
        print(f"[DART] get_company_overview error: {e}")
    return {}


def get_financial_statements(corp_code: str, bsns_year: str, reprt_code: str = "11011") -> list[dict]:
    """재무제표 주요계정 조회
    reprt_code: 11011=사업보고서, 11012=반기, 11013=1분기, 11014=3분기
    """
    url = f"{DART_BASE_URL}/fnlttSinglAcntAll.json"
    params = {
        "crtfc_key": DART_API_KEY,
        "corp_code": corp_code,
        "bsns_year": bsns_year,
        "reprt_code": reprt_code,
        "fs_div": "OFS",
    }

    try:
        resp = requests.get(url, params=params, timeout=15)
        data = resp.json()
        if data.get("status") == "000":
            return data.get("list", [])
    except Exception as e:
        print(f"[DART] get_financial_statements error: {e}")
    return []


def get_multi_year_financials(corp_code: str, years: list[str] = None) -> dict:
    """다년도 재무데이터 수집 (기본: 2023~2025 사업보고서)"""
    if years is None:
        years = ["2025", "2024", "2023"]

    result = {}
    key_accounts = [
        "자산총계", "부채총계", "자본총계",
        "매출액", "영업이익", "당기순이익",
        "유동자산", "유동부채", "비유동부채",
    ]

    for year in years:
        statements = get_financial_statements(corp_code, year)
        year_data = {}
        for item in statements:
            acnt_nm = item.get("account_nm", "")
            if acnt_nm in key_accounts:
                amount = item.get("thstrm_amount", "0")
                amount = amount.replace(",", "") if amount else "0"
                try:
                    year_data[acnt_nm] = int(amount)
                except ValueError:
                    year_data[acnt_nm] = 0
        result[year] = year_data

    return result


def calculate_financial_ratios(financials: dict) -> dict:
    """재무비율 계산 (안정성, 수익성, 성장성)"""
    ratios = {}

    for year, data in financials.items():
        total_assets = data.get("자산총계", 0)
        total_liabilities = data.get("부채총계", 0)
        total_equity = data.get("자본총계", 0)
        revenue = data.get("매출액", 0)
        operating_income = data.get("영업이익", 0)
        net_income = data.get("당기순이익", 0)
        current_assets = data.get("유동자산", 0)
        current_liabilities = data.get("유동부채", 0)

        year_ratios = {}

        if total_equity > 0:
            year_ratios["부채비율(%)"] = round(total_liabilities / total_equity * 100, 2)
        if current_liabilities > 0:
            year_ratios["유동비율(%)"] = round(current_assets / current_liabilities * 100, 2)
        if total_assets > 0:
            year_ratios["자기자본비율(%)"] = round(total_equity / total_assets * 100, 2)

        if revenue > 0:
            year_ratios["영업이익률(%)"] = round(operating_income / revenue * 100, 2)
            year_ratios["순이익률(%)"] = round(net_income / revenue * 100, 2)
        if total_assets > 0:
            year_ratios["ROA(%)"] = round(net_income / total_assets * 100, 2)
        if total_equity > 0:
            year_ratios["ROE(%)"] = round(net_income / total_equity * 100, 2)

        ratios[year] = year_ratios

    sorted_years = sorted(financials.keys())
    for i in range(1, len(sorted_years)):
        curr_year = sorted_years[i]
        prev_year = sorted_years[i - 1]
        prev_revenue = financials[prev_year].get("매출액", 0)
        curr_revenue = financials[curr_year].get("매출액", 0)
        prev_net = financials[prev_year].get("당기순이익", 0)
        curr_net = financials[curr_year].get("당기순이익", 0)

        if prev_revenue > 0:
            ratios[curr_year]["매출성장률(%)"] = round((curr_revenue - prev_revenue) / prev_revenue * 100, 2)
        if prev_net > 0:
            ratios[curr_year]["순이익성장률(%)"] = round((curr_net - prev_net) / prev_net * 100, 2)

    return ratios
