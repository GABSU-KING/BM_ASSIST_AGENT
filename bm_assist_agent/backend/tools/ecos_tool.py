"""한국은행 ECOS API 도구 - 거시경제지표 조회

ECOS Open API: https://ecos.bok.or.kr/api/
"""

import os
import requests
from datetime import date
from dotenv import load_dotenv

load_dotenv()

ECOS_BASE_URL = "https://ecos.bok.or.kr/api/StatisticSearch"


def _get_ecos_api_key() -> str:
    return os.getenv("ECOS_API_KEY", "")


def _get_default_dates(period: str) -> tuple[str, str]:
    """기간 유형에 따라 최근 24개월/8분기 날짜 범위 자동 계산"""
    today = date.today()

    if period == "M":
        end_month = today.month - 2
        end_year = today.year
        if end_month <= 0:
            end_month += 12
            end_year -= 1
        start_year = end_year - 2
        start_month = end_month
        return f"{start_year}{start_month:02d}", f"{end_year}{end_month:02d}"

    elif period == "Q":
        cur_q = (today.month - 1) // 3 + 1
        end_q = cur_q - 1
        end_year = today.year
        if end_q == 0:
            end_q = 4
            end_year -= 1
        start_year = end_year - 2
        start_q = end_q
        return f"{start_year}Q{start_q}", f"{end_year}Q{end_q}"

    else:
        end_year = today.year - 1
        start_year = end_year - 3
        return str(start_year), str(end_year)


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
        "unit": "연%",
        "stat_code": "121Y006",
        "period": "M",
        "items": ["BECBLA01"],
    },
    "usd_krw": {
        "name": "원/달러 환율(월평균)",
        "unit": "원",
        "stat_code": "731Y004",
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
        "items": ["FME"],
    },
    "exports": {
        "name": "수출금액지수(2020=100)",
        "unit": "지수",
        "stat_code": "403Y001",
        "period": "M",
        "items": ["*AA"],
    },
    "imports": {
        "name": "수입금액지수(2020=100)",
        "unit": "지수",
        "stat_code": "403Y003",
        "period": "M",
        "items": ["*AA"],
    },
    "oil_price": {
        "name": "에너지가격변동률(한국)",
        "unit": "%",
        "stat_code": "902Y006",
        "period": "M",
        "items": ["KR"],
    },
    "commodity_index": {
        "name": "원자재가격지수(한국, 2015=100)",
        "unit": "지수",
        "stat_code": "902Y002",
        "period": "M",
        "items": ["KOR"],
    },
    "production_index": {
        "name": "광공업생산지수(2020=100)",
        "unit": "지수",
        "stat_code": "901Y033",
        "period": "M",
        "items": ["AB00", "1"],
    },
    "facility_investment": {
        "name": "설비투자지수(자본재, 2020=100)",
        "unit": "지수",
        "stat_code": "901Y034",
        "period": "M",
        "items": ["I31AA"],
    },
    "bsi_funding": {
        "name": "BSI 자금사정전망(전산업)",
        "unit": "지수",
        "stat_code": "512Y014",
        "period": "M",
        "items": ["99988", "BO"],
    },
    "bsi_sales_outlook": {
        "name": "BSI 매출전망(전산업)",
        "unit": "지수",
        "stat_code": "512Y014",
        "period": "M",
        "items": ["99988", "BB"],
    },
    "trade_balance": {
        "name": "경상수지(상품수지)",
        "unit": "백만달러",
        "stat_code": "301Y013",
        "period": "Q",
        "items": ["100000"],
    },
    "industry_production": {
        "name": "전산업생산지수(농림어업제외, 2020=100)",
        "unit": "지수",
        "stat_code": "901Y033",
        "period": "M",
        "items": ["A00", "1"],
    },
}

# ===== 민감유형별 조회 지표 매핑 =====

TYPE_INDICATORS = {
    "C1": ["consumer_sentiment", "cpi"],
    "C2": ["base_rate", "loan_rate"],
    "C3": ["usd_krw", "exports"],
    "C4": ["oil_price", "commodity_index"],
    "C5": ["production_index", "facility_investment"],
    "C6": ["trade_balance"],
    "C7": ["oil_price", "exports"],
    "C8": ["bsi_funding", "bsi_sales_outlook"],
}


def fetch_ecos(stat_code: str, period: str, start_date: str, end_date: str, item_codes: list[str]) -> list[dict]:
    """ECOS API 단일 지표 조회"""
    api_key = _get_ecos_api_key()
    if not api_key:
        return []

    items_path = "/".join(item_codes)
    url = f"{ECOS_BASE_URL}/{api_key}/json/kr/1/36/{stat_code}/{period}/{start_date}/{end_date}/{items_path}"

    try:
        resp = requests.get(url, timeout=10)
        if resp.status_code != 200:
            return []

        data = resp.json()

        if "RESULT" in data:
            code = data["RESULT"].get("CODE", "")
            msg = data["RESULT"].get("MESSAGE", "")
            print(f"[ECOS] {stat_code}/{items_path}: {code} {msg}")
            return []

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


def get_indicator(indicator_key: str, start_date: str = "", end_date: str = "") -> dict:
    """지표 키로 단일 ECOS 지표 데이터 조회"""
    config = INDICATOR_CONFIGS.get(indicator_key)
    if not config:
        return {"name": indicator_key, "data": [], "unit": ""}

    if not start_date or not end_date:
        start_date, end_date = _get_default_dates(config["period"])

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


def get_indicators_for_types(sensitivity_types: list[str]) -> dict:
    """민감유형 리스트에 해당하는 모든 ECOS 지표를 조회

    Returns:
        dict: {indicator_key: {"name": ..., "unit": ..., "data": [...]}, ...}
    """
    fetched = {}
    for stype in sensitivity_types:
        indicator_keys = TYPE_INDICATORS.get(stype, [])
        for key in indicator_keys:
            if key not in fetched:
                fetched[key] = get_indicator(key)
    return fetched


def format_indicators_table(indicators: dict) -> str:
    """조회된 지표들을 마크다운 테이블로 포맷 (최근 6개월)"""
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
