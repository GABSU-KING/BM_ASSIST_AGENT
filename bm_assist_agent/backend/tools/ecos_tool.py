"""한국은행 ECOS API 도구 - 거시경제지표 조회

ECOS Open API: https://ecos.bok.or.kr/api/
통계표코드/항목코드는 ECOS 사이트에서 확인 가능
"""

import os
import requests
from dotenv import load_dotenv

load_dotenv()

ECOS_API_KEY = os.getenv("ECOS_API_KEY", "")
ECOS_BASE_URL = "https://ecos.bok.or.kr/api/StatisticSearch"

# ===== 유형별 조회 대상 지표 정의 =====

INDICATOR_CONFIGS = {
    "base_rate": {
        "name": "한국은행 기준금리",
        "unit": "%",
        "stat_code": "722Y001",
        "period": "M",
        "items": ["0101000"],
    },
    "loan_rate": {
        "name": "예금은행 대출금리(신규)",
        "unit": "%",
        "stat_code": "721Y001",
        "period": "M",
        "items": ["1070000", "L"],
    },
    "usd_krw": {
        "name": "원/달러 환율",
        "unit": "원",
        "stat_code": "731Y001",
        "period": "M",
        "items": ["0000001"],
    },
    "cpi": {
        "name": "소비자물가지수(2020=100)",
        "unit": "지수",
        "stat_code": "901Y009",
        "period": "M",
        "items": ["0"],
    },
    "consumer_sentiment": {
        "name": "소비자심리지수(CCSI)",
        "unit": "지수",
        "stat_code": "511Y002",
        "period": "M",
        "items": ["FME", "CSIFME01"],
    },
    "exports": {
        "name": "수출금액",
        "unit": "백만달러",
        "stat_code": "403Y001",
        "period": "M",
        "items": ["000000001"],
    },
    "imports": {
        "name": "수입금액",
        "unit": "백만달러",
        "stat_code": "403Y001",
        "period": "M",
        "items": ["000000002"],
    },
    "oil_price": {
        "name": "국제유가(두바이유)",
        "unit": "달러/배럴",
        "stat_code": "902Y004",
        "period": "M",
        "items": ["4010101"],
    },
    "commodity_index": {
        "name": "1차산품가격지수",
        "unit": "지수",
        "stat_code": "902Y002",
        "period": "M",
        "items": ["AAAA11"],
    },
    "production_index": {
        "name": "광공업생산지수(2020=100)",
        "unit": "지수",
        "stat_code": "901Y033",
        "period": "M",
        "items": ["BA", "I"],
    },
    "facility_investment": {
        "name": "설비투자지수(2020=100)",
        "unit": "지수",
        "stat_code": "901Y033",
        "period": "M",
        "items": ["BA", "G"],
    },
    "bsi_funding": {
        "name": "BSI 자금사정(전산업)",
        "unit": "지수",
        "stat_code": "512Y014",
        "period": "M",
        "items": ["AA", "000", "J"],
    },
    "bsi_sales_outlook": {
        "name": "BSI 매출전망(전산업)",
        "unit": "지수",
        "stat_code": "512Y014",
        "period": "M",
        "items": ["AA", "000", "A"],
    },
    "gov_expenditure": {
        "name": "정부지출(총지출)",
        "unit": "조원",
        "stat_code": "301Y013",
        "period": "Q",
        "items": ["10601"],
    },
    "trade_volume": {
        "name": "수출입물동량지수",
        "unit": "지수",
        "stat_code": "901Y033",
        "period": "M",
        "items": ["BA", "J"],
    },
}

# ===== 민감유형별 조회 지표 매핑 =====

TYPE_INDICATORS = {
    "C1": ["consumer_sentiment", "cpi"],
    "C2": ["base_rate", "loan_rate"],
    "C3": ["usd_krw", "exports"],
    "C4": ["oil_price", "commodity_index"],
    "C5": ["production_index", "facility_investment"],
    "C6": ["gov_expenditure"],
    "C7": ["oil_price", "trade_volume"],
    "C8": ["bsi_funding", "bsi_sales_outlook"],
}


def fetch_ecos(stat_code: str, period: str, start_date: str, end_date: str, item_codes: list[str]) -> list[dict]:
    """ECOS API 단일 지표 조회

    Args:
        stat_code: 통계표코드
        period: M(월), Q(분기), A(연)
        start_date: 시작일 (YYYYMM or YYYY)
        end_date: 종료일
        item_codes: 항목코드 리스트

    Returns:
        list[dict]: [{"time": "202401", "value": "3.50"}, ...]
    """
    if not ECOS_API_KEY:
        return []

    items_path = "/".join(item_codes)
    url = f"{ECOS_BASE_URL}/{ECOS_API_KEY}/json/kr/1/24/{stat_code}/{period}/{start_date}/{end_date}/{items_path}"

    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code != 200:
            return []

        data = resp.json()
        stat = data.get("StatisticSearch", {})
        rows = stat.get("row", [])

        results = []
        for row in rows:
            results.append({
                "time": row.get("TIME", ""),
                "value": row.get("DATA_VALUE", ""),
                "unit": row.get("UNIT_NAME", ""),
            })
        return results

    except Exception as e:
        print(f"[ECOS] fetch error ({stat_code}): {e}")
        return []


def get_indicator(indicator_key: str, start_date: str = "202301", end_date: str = "202412") -> dict:
    """지표 키로 단일 ECOS 지표 데이터 조회"""
    config = INDICATOR_CONFIGS.get(indicator_key)
    if not config:
        return {"name": indicator_key, "data": [], "unit": ""}

    data = fetch_ecos(
        config["stat_code"],
        config["period"],
        start_date,
        end_date,
        config["items"],
    )

    return {
        "name": config["name"],
        "unit": config["unit"],
        "data": data,
    }


def get_indicators_for_types(sensitivity_types: list[str], start_date: str = "202301", end_date: str = "202412") -> dict:
    """민감유형 리스트에 해당하는 모든 ECOS 지표를 조회

    Returns:
        dict: {indicator_key: {"name": ..., "unit": ..., "data": [...]}, ...}
    """
    fetched = {}
    for stype in sensitivity_types:
        indicator_keys = TYPE_INDICATORS.get(stype, [])
        for key in indicator_keys:
            if key not in fetched:
                fetched[key] = get_indicator(key, start_date, end_date)
    return fetched


def format_indicators_table(indicators: dict) -> str:
    """조회된 지표들을 마크다운 테이블로 포맷

    최근 6개월 데이터를 테이블로 표시
    """
    if not indicators:
        return "조회된 거시경제지표가 없습니다."

    sections = []
    for key, info in indicators.items():
        name = info["name"]
        unit = info["unit"]
        data = info.get("data", [])

        if not data:
            sections.append(f"**{name}** ({unit}): 데이터 없음\n")
            continue

        recent = data[-6:] if len(data) > 6 else data
        header = "| 시점 | " + " | ".join(r["time"] for r in recent) + " |"
        sep = "| --- | " + " | ".join(["---:"] * len(recent)) + " |"
        vals = "| 값 | " + " | ".join(r["value"] for r in recent) + " |"

        sections.append(f"**{name}** (단위: {unit})\n\n{header}\n{sep}\n{vals}\n")

    return "\n".join(sections) if sections else "조회된 거시경제지표가 없습니다."
