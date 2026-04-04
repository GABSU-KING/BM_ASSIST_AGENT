"""OpenDART API 도구 - 기업 재무정보 조회

재무제표 조회 우선순위:
1. DART 사업보고서 문서(XML/HTML) 직접 파싱
   - 감사보고서에 첨부된 재무제표(재무상태표 + 포괄손익계산서)를 HTML 테이블 파싱
   - 한 번 다운로드로 당기/전기 2개년 데이터 추출
2. fnlttSinglAcntAll.json API (구조화 데이터, 폴백)
   - sj_div='BS' → 재무상태표, sj_div='IS'/'CIS' → 포괄손익계산서
   - OFS(개별) 우선, CFS(연결) 폴백
"""

import os
import io
import re
import zipfile
import xml.etree.ElementTree as ET
import requests
from dotenv import load_dotenv

load_dotenv()

DART_BASE_URL = "https://opendart.fss.or.kr/api"

_corp_cache: list | None = None


# ─────────────────────────────────────────────
# 기업코드 조회
# ─────────────────────────────────────────────

def _get_dart_api_key() -> str:
    return os.getenv("DART_API_KEY", "")


def _load_corp_list() -> list:
    """CORPCODE.xml을 다운로드하여 파싱 (캐싱)"""
    global _corp_cache
    if _corp_cache is not None:
        return _corp_cache

    api_key = _get_dart_api_key()
    if not api_key:
        print("[DART] DART_API_KEY가 설정되지 않았습니다.")
        return []

    url = f"{DART_BASE_URL}/corpCode.xml"
    params = {"crtfc_key": api_key}
    try:
        resp = requests.get(url, params=params, timeout=30)
        if resp.status_code != 200:
            print(f"[DART] corpCode.xml HTTP {resp.status_code}")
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
    """DART에서 기업명 부분일치 후보 목록 반환"""
    corps = _load_corp_list()
    candidates = []
    for entry in corps:
        if company_name in entry["corp_name"]:
            candidates.append(entry)

    def sort_key(c):
        is_exact = 0 if c["corp_name"] == company_name else 1
        is_listed = 0 if c["stock_code"] else 1
        return (is_exact, is_listed, len(c["corp_name"]))

    candidates.sort(key=sort_key)
    return candidates[:max_results]


def get_company_overview(corp_code: str) -> dict:
    """기업 개황 조회"""
    url = f"{DART_BASE_URL}/company.json"
    params = {"crtfc_key": _get_dart_api_key(), "corp_code": corp_code}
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


# ─────────────────────────────────────────────
# 사업보고서 문서 기반 재무제표 파싱 (1순위)
# ─────────────────────────────────────────────

def _get_annual_report_rcept_nos(corp_code: str, years: list[str]) -> dict[str, str]:
    """각 사업연도의 사업보고서 rcept_no 조회 (연도 → rcept_no 매핑)

    사업보고서는 사업연도 다음 해 3~4월에 제출됨.
    예) 2024년 사업보고서 → 2025년 3~4월 제출
    """
    api_key = _get_dart_api_key()
    result = {}

    for year in years:
        y = int(year)
        bgn_de = f"{y+1}0101"
        end_de = f"{y+1}1231"

        try:
            resp = requests.get(
                f"{DART_BASE_URL}/list.json",
                params={
                    "crtfc_key": api_key,
                    "corp_code": corp_code,
                    "pblntf_ty": "A",
                    "bgn_de": bgn_de,
                    "end_de": end_de,
                    "page_count": 20,
                },
                timeout=15,
            )
            data = resp.json()
            if data.get("status") != "000":
                continue

            for item in data.get("list", []):
                title = item.get("report_nm", "")
                if "사업보고서" in title and "분기" not in title and "반기" not in title:
                    result[year] = item.get("rcept_no", "")
                    break

        except Exception as e:
            print(f"[DART] filing list error {year}: {e}")

    return result


def _download_dart_xml(rcept_no: str) -> str | None:
    """DART 문서 다운로드 후 XML 텍스트 반환"""
    api_key = _get_dart_api_key()
    try:
        resp = requests.get(
            f"{DART_BASE_URL}/document.xml",
            params={"crtfc_key": api_key, "rcept_no": rcept_no},
            timeout=120,
        )
        if resp.status_code != 200:
            print(f"[DART] document.xml HTTP {resp.status_code}")
            return None
        with zipfile.ZipFile(io.BytesIO(resp.content)) as zf:
            for name in zf.namelist():
                if name.lower().endswith(".xml"):
                    content = zf.read(name).decode("utf-8", errors="replace")
                    print(f"[DART] document downloaded: {name} ({len(content):,} chars)")
                    return content
    except Exception as e:
        print(f"[DART] document download error: {e}")
    return None


def _parse_dart_table_rows(table_html: str) -> list[list[str]]:
    """DART XML 테이블에서 행/열 텍스트 추출"""
    rows = re.findall(r"<TR[^>]*>(.*?)</TR>", table_html, re.DOTALL)
    result = []
    for row in rows:
        cells = re.findall(r"<T[DH][^>]*>(.*?)</T[DH]>", row, re.DOTALL)
        texts = []
        for cell in cells:
            txt = re.sub(r"<[^>]+>", " ", cell)
            txt = re.sub(r"\s+", " ", txt).strip()
            texts.append(txt)
        if any(t.strip() for t in texts):
            result.append(texts)
    return result


def _normalize_dart_account(name: str) -> str:
    """DART 재무제표 계정명 정규화

    - 유니코드·ASCII 로마자 및 아라비아 숫자 접두사 제거: Ⅰ., I., 1. 등
    - 한글 사이 서식 공백 제거: '자 산 총 계' → '자산총계'
    - 괄호 표기 정리
    """
    name = name.strip()
    # 유니코드 로마 숫자 접두사 제거 (Ⅰ., Ⅱ., ... Ⅹ.)
    name = re.sub(r"^[ⅠⅡⅢⅣⅤⅥⅦⅧⅨⅩⅰⅱⅲⅳⅴ]+\.\s*", "", name)
    # ASCII 로마 숫자 접두사 제거 (I., II., III., IV., ..., XII.)
    # \s* 추가: "VII . " 처럼 숫자와 점 사이 공백 허용 (DART 소형사 문서에서 발생)
    # 순서 중요: 긴 패턴 먼저 (VIII 전에 I 매칭 방지)
    name = re.sub(r"^(?:XII|VIII|VII|IX|XI|VI|IV|III|II|X|I|V)\s*\.\s*", "", name)
    # 아라비아 숫자 접두사 제거 (1., 2., ...)
    name = re.sub(r"^\d+\.\s*", "", name)
    # 한글/숫자/괄호 사이의 서식 공백 제거
    name = re.sub(r"(?<=[가-힣0-9()A-Za-z])\s+(?=[가-힣0-9()A-Za-z])", "", name)
    # 괄호 앞뒤 공백 정리
    name = re.sub(r"\s*\(\s*", "(", name)
    name = re.sub(r"\s*\)\s*", ")", name)
    return name.strip()


def _parse_dart_amount(text: str) -> int:
    """DART 표에서 금액 문자열 파싱 (괄호는 음수)"""
    if not text or text.strip() in ("", "-", "—", "ㅡ"):
        return 0
    text = text.strip()
    negative = text.startswith("(") and text.endswith(")")
    text = text.strip("()")
    text = re.sub(r"[,\s]", "", text)
    try:
        val = int(text)
        return -val if negative else val
    except ValueError:
        return 0


def _detect_unit_multiplier(title_plain: str) -> int:
    """재무제표 제목에서 금액 단위를 감지하여 '원(KRW)' 환산 배수 반환

    DART API는 원 단위로 값을 반환하므로, 문서에서 파싱한 값도 원 단위로 통일.
    예) '(단위 : 백만원)' → 1_000_000 (곱하기)
        '(단위 : 천원)' → 1_000
        '(단위 : 원)' → 1
    """
    compact = re.sub(r"\s+", "", title_plain)
    if "단위:백만원" in compact or "단위:백만" in compact:
        return 1_000_000
    elif "단위:천원" in compact:
        return 1_000
    elif "단위:원" in compact or "단위:KRW" in compact:
        return 1
    # 기본: 원으로 가정 (소형사)
    return 1


def _extract_amounts_from_table_rows(
    rows: list[list[str]],
    unit_multiplier: int = 1,
) -> tuple[dict, dict]:
    """재무제표 테이블 행에서 당기/전기 계정 금액 추출 (원 단위로 통일)

    DART 재무제표 셀 구조 (테이블마다 다름):
    ① 6셀 (대형사 표준): [계정명, 주석, 당기_상세, 당기_소계, 전기_상세, 전기_소계]
       - 당기 = cells[2] or cells[3]  (하나만 채워짐)
       - 전기 = cells[4] or cells[5]
    ② 4셀 (손익계산서 일반): [계정명, 주석, 당기, 전기]
    ③ 5셀 (3기간 재무상태표): [계정명, 주석, 당기말, 전기말, 전기초]
       - 당기 = cells[2], 전기 = cells[3]

    unit_multiplier: 백만원→원(1,000,000), 천원→원(1,000), 원 그대로(1)
    모든 반환값은 원(KRW) 단위 — DART API 결과와 동일 단위로 통일
    """
    current_data: dict = {}
    prior_data: dict = {}

    for row in rows:
        if not row or len(row) < 2:
            continue

        acnt_raw = row[0]
        normalized = _normalize_dart_account(acnt_raw)

        # 헤더 행 / 빈 행 스킵
        if not normalized or normalized in ("과목", "주석", "과 목", "주 석"):
            continue
        # 한글이 없는 행 스킵 (숫자·특수문자만인 행)
        if not re.search(r"[가-힣]", normalized):
            continue

        if len(row) >= 6:
            # ① 6셀: 상세/소계 구조 (대형사)
            curr_str = row[2] if row[2].strip() else row[3]
            prev_str = row[4] if row[4].strip() else row[5]
        elif len(row) >= 4:
            # ② 4셀 또는 ③ 5셀: 직접 당기/전기
            curr_str = row[2]
            prev_str = row[3]
        elif len(row) >= 3:
            curr_str = row[1]
            prev_str = row[2]
        else:
            continue

        curr_val = _parse_dart_amount(curr_str)
        prev_val = _parse_dart_amount(prev_str)

        # 원 단위로 환산 (백만원·천원 → 원)
        if unit_multiplier != 1:
            curr_val = curr_val * unit_multiplier if curr_val else 0
            prev_val = prev_val * unit_multiplier if prev_val else 0

        # 첫 번째 등장 값만 사용
        if normalized not in current_data and curr_val != 0:
            current_data[normalized] = curr_val
        if normalized not in prior_data and prev_val != 0:
            prior_data[normalized] = prev_val

    return current_data, prior_data


# 재무상태표로 인식되는 테이블 제목 키워드
_BS_TITLE_KEYWORDS = ("재무상태표",)
# 포괄손익계산서/손익계산서 제목 키워드
_IS_TITLE_KEYWORDS = ("포괄손익계산서", "손익계산서")


def _extract_fs_from_dart_xml(xml_content: str) -> dict[str, dict[str, dict]]:
    """DART XML에서 재무상태표 + 포괄손익계산서 파싱

    Returns:
        {
            "current": {"재무상태표": {계정:금액}, "포괄손익계산서": {계정:금액}},
            "prior":   {"재무상태표": {계정:금액}, "포괄손익계산서": {계정:금액}},
        }
    """
    # 재무제표 섹션 탐색: 테이블이 가장 많은 SECTION-1 선택
    # (감사보고서 본문과 재무제표 첨부 중, 재무제표 첨부에 테이블이 훨씬 많음)
    sections = re.findall(r"<SECTION-1[^>]*>(.*?)</SECTION-1>", xml_content, re.DOTALL)
    target_xml = xml_content
    if sections:
        # 테이블 수가 가장 많은 섹션 선택 (=재무제표 데이터 섹션)
        target_xml = max(sections, key=lambda s: s.count("<TABLE"))

    # 모든 테이블 추출
    tables_raw = re.findall(r"<TABLE[^>]*>(.*?)</TABLE>", target_xml, re.DOTALL)

    current_bs: dict = {}
    current_is: dict = {}
    prior_bs: dict = {}
    prior_is: dict = {}

    i = 0
    while i < len(tables_raw):
        tbl = tables_raw[i]
        # 테이블에서 순수 텍스트 추출 (제목 감지용)
        plain = re.sub(r"<[^>]+>", " ", tbl)
        plain = re.sub(r"\s+", " ", plain).strip()

        # DART XML은 한글 사이에 공백이 들어가는 경우가 많음 (예: '재 무 상 태 표')
        # → 공백 제거 버전으로 비교
        plain_compact = re.sub(r"\s+", "", plain)

        is_title = "과목" not in plain_compact

        # 재무상태표 제목 감지 → 다음 테이블이 데이터
        if is_title and any(kw.replace(" ", "") in plain_compact for kw in _BS_TITLE_KEYWORDS):
            if i + 1 < len(tables_raw):
                unit_mul = _detect_unit_multiplier(plain)
                rows = _parse_dart_table_rows(tables_raw[i + 1])
                curr, prev = _extract_amounts_from_table_rows(rows, unit_mul)
                if curr and not current_bs:
                    current_bs = curr
                    prior_bs = prev
                    unit_label = f"백만원×{unit_mul//1_000_000}" if unit_mul >= 1_000_000 else f"단위×{unit_mul}"
                    print(f"[DART] 재무상태표 파싱: 당기 {len(curr)}개, 전기 {len(prev)}개 계정 ({unit_label}→원)")
                i += 2
                continue

        # 포괄손익계산서/손익계산서 제목 감지 → 다음 테이블이 데이터
        elif is_title and any(kw.replace(" ", "") in plain_compact for kw in _IS_TITLE_KEYWORDS):
            if i + 1 < len(tables_raw):
                unit_mul = _detect_unit_multiplier(plain)
                rows = _parse_dart_table_rows(tables_raw[i + 1])
                curr, prev = _extract_amounts_from_table_rows(rows, unit_mul)
                if curr and not current_is:
                    current_is = curr
                    prior_is = prev
                    unit_label = f"백만원×{unit_mul//1_000_000}" if unit_mul >= 1_000_000 else f"단위×{unit_mul}"
                    print(f"[DART] 포괄손익계산서 파싱: 당기 {len(curr)}개, 전기 {len(prev)}개 계정 ({unit_label}→원)")
                i += 2
                continue

        i += 1

    return {
        "current": {"재무상태표": current_bs, "포괄손익계산서": current_is},
        "prior": {"재무상태표": prior_bs, "포괄손익계산서": prior_is},
    }


def _merge_fs_data(bs_data: dict, is_data: dict) -> dict:
    """재무상태표 + 포괄손익계산서 데이터 병합"""
    merged = {}
    merged.update(bs_data)
    merged.update(is_data)
    return merged


# 표준 계정명 - 문서 파싱 결과에서 수집할 계정
_TARGET_BS_ACCOUNTS = {
    "자산총계", "부채총계", "자본총계",
    "유동자산", "유동부채", "비유동자산", "비유동부채",
    "현금및현금성자산", "매출채권", "재고자산",
    "단기차입금", "이익잉여금",
}
_TARGET_IS_ACCOUNTS = {
    "매출액", "영업이익", "당기순이익",
    "매출원가", "판매비와관리비", "법인세비용차감전순이익",
}

# 문서 계정명 → 표준 계정명 매핑
_DOC_ACCOUNT_ALIAS = {
    "수익(매출액)": "매출액",
    "영업수익": "매출액",
    "영업이익(손실)": "영업이익",
    "당기순이익(손실)": "당기순이익",
    "계속영업이익(손실)": "당기순이익",
    "법인세비용차감전순이익(손실)": "법인세비용차감전순이익",
    "자산합계": "자산총계",
    "부채합계": "부채총계",
    "자본합계": "자본총계",
}


def _filter_target_accounts(raw_data: dict, target_set: set) -> dict:
    """파싱된 전체 계정에서 필요 계정만 추출 + 별칭 정규화"""
    result = {}
    for raw_name, amount in raw_data.items():
        std_name = _DOC_ACCOUNT_ALIAS.get(raw_name, raw_name)
        if std_name in target_set and std_name not in result:
            result[std_name] = amount
    return result


def get_financial_from_dart_document(
    corp_code: str, years: list[str] = None
) -> dict:
    """DART 사업보고서 문서에서 재무상태표 + 포괄손익계산서 직접 파싱

    - III. 재무에 관한 사항 > 4. 재무제표 (감사보고서 첨부 재무제표)
    - 1회 다운로드로 당기/전기 2개년 데이터 추출
    - OFS(개별) 기준; OFS 없으면 CFS(연결) 감사보고서 사용

    Returns:
        {year: {계정명: 금액(원), "_source": "doc"}, ...}
    """
    if years is None:
        years = ["2025", "2024", "2023"]

    result = {y: {} for y in years}

    # 각 연도의 사업보고서 rcept_no 수집
    rcept_map = _get_annual_report_rcept_nos(corp_code, years)

    if not rcept_map:
        print(f"[DART] {corp_code}: DART 공시 없음")
        return result

    # 이미 처리한 rcept_no 추적 (중복 다운로드 방지)
    processed_rcepts: dict[str, str] = {}  # rcept_no → xml_content

    for year in years:
        rcept_no = rcept_map.get(year)
        if not rcept_no:
            print(f"[DART] {year}: 사업보고서 없음")
            continue

        # 캐시 확인
        if rcept_no not in processed_rcepts:
            xml_content = _download_dart_xml(rcept_no)
            if xml_content:
                processed_rcepts[rcept_no] = xml_content
            else:
                continue

        xml_content = processed_rcepts[rcept_no]
        fs_data = _extract_fs_from_dart_xml(xml_content)

        # 당기 데이터 → year
        curr_bs = _filter_target_accounts(fs_data["current"]["재무상태표"], _TARGET_BS_ACCOUNTS)
        curr_is = _filter_target_accounts(fs_data["current"]["포괄손익계산서"], _TARGET_IS_ACCOUNTS)
        curr_merged = _merge_fs_data(curr_bs, curr_is)

        if curr_merged:
            curr_merged["_source"] = "doc"
            result[year] = curr_merged
            print(f"[DART] {year} (문서): {len(curr_merged)-1}개 계정 추출")

        # 전기 데이터 → year-1 (이미 없는 경우만)
        prev_year = str(int(year) - 1)
        if prev_year in years and not result.get(prev_year):
            prev_bs = _filter_target_accounts(fs_data["prior"]["재무상태표"], _TARGET_BS_ACCOUNTS)
            prev_is = _filter_target_accounts(fs_data["prior"]["포괄손익계산서"], _TARGET_IS_ACCOUNTS)
            prev_merged = _merge_fs_data(prev_bs, prev_is)
            if prev_merged:
                prev_merged["_source"] = "doc(전기)"
                result[prev_year] = prev_merged
                print(f"[DART] {prev_year} (문서-전기): {len(prev_merged)-1}개 계정 추출")

    return result


# ─────────────────────────────────────────────
# fnlttSinglAcntAll API 기반 (폴백)
# ─────────────────────────────────────────────

def _parse_amount(value: str) -> int:
    """금액 문자열을 int로 변환."""
    if not value:
        return 0
    try:
        return int(value.replace(",", "").strip())
    except (ValueError, AttributeError):
        return 0


def get_financial_statements(
    corp_code: str, bsns_year: str,
    reprt_code: str = "11011", fs_div: str = "OFS"
) -> list[dict]:
    """재무제표 계정 전체 조회 (fnlttSinglAcntAll.json)"""
    url = f"{DART_BASE_URL}/fnlttSinglAcntAll.json"
    params = {
        "crtfc_key": _get_dart_api_key(),
        "corp_code": corp_code,
        "bsns_year": bsns_year,
        "reprt_code": reprt_code,
        "fs_div": fs_div,
    }
    try:
        resp = requests.get(url, params=params, timeout=15)
        data = resp.json()
        if data.get("status") == "000":
            return data.get("list", [])
        print(f"[DART] fnlttSinglAcntAll {bsns_year}/{fs_div}: {data.get('message','')}")
    except Exception as e:
        print(f"[DART] get_financial_statements error: {e}")
    return []


# 재무상태표 (BS) 조회 계정
BS_ACCOUNTS = {
    "자산총계", "부채총계", "자본총계",
    "유동자산", "유동부채", "비유동자산", "비유동부채",
    "현금및현금성자산", "매출채권", "재고자산",
    "단기차입금", "이익잉여금",
}

# 포괄손익계산서 (IS/CIS) 조회 계정 (모든 별칭 포함)
IS_ACCOUNTS = {
    "매출액", "수익(매출액)", "영업수익",
    "영업이익", "영업이익(손실)",
    "당기순이익", "당기순이익(손실)", "계속영업이익(손실)",
    "매출원가", "판매비와관리비",
    "법인세비용차감전순이익", "법인세비용차감전순이익(손실)",
}

# API 계정명 정규화 매핑
ACCOUNT_NAME_MAP = {
    "수익(매출액)": "매출액",
    "영업수익": "매출액",
    "영업이익(손실)": "영업이익",
    "당기순이익(손실)": "당기순이익",
    "계속영업이익(손실)": "당기순이익",
    "법인세비용차감전순이익(손실)": "법인세비용차감전순이익",
}


def _normalize_account_name(name: str) -> str:
    return ACCOUNT_NAME_MAP.get(name, name)


def _extract_accounts_from_statements(
    statements: list[dict],
    bs_accounts: set,
    is_accounts: set,
) -> dict:
    """fnlttSinglAcntAll 응답에서 BS/IS/CIS sj_div 필터링 후 계정 추출"""
    result = {}
    income_divs = ["IS", "CIS"]

    for item in statements:
        sj_div = item.get("sj_div", "")
        raw_name = item.get("account_nm", "")
        normalized_name = _normalize_account_name(raw_name)

        if sj_div == "BS" and raw_name in bs_accounts:
            if normalized_name not in result:
                result[normalized_name] = _parse_amount(item.get("thstrm_amount", ""))
        elif sj_div in income_divs and raw_name in is_accounts:
            if normalized_name not in result:
                result[normalized_name] = _parse_amount(item.get("thstrm_amount", ""))

    return result


def _get_financials_via_api(corp_code: str, year: str) -> dict:
    """fnlttSinglAcntAll API로 단일 연도 재무데이터 조회 (OFS→CFS 폴백)"""
    stmts = get_financial_statements(corp_code, year, "11011", "OFS")
    fs_type = "OFS"
    if not stmts:
        stmts = get_financial_statements(corp_code, year, "11011", "CFS")
        fs_type = "CFS" if stmts else ""
        if stmts:
            print(f"[DART] {year}: OFS 없음 → CFS 사용")
    if not stmts:
        return {}
    data = _extract_accounts_from_statements(stmts, BS_ACCOUNTS, IS_ACCOUNTS)
    data["_fs_type"] = fs_type
    return data


# ─────────────────────────────────────────────
# 통합 다년도 재무데이터 조회 (문서 우선 → API 폴백)
# ─────────────────────────────────────────────

def get_multi_year_financials(corp_code: str, years: list[str] = None) -> dict:
    """다년도 재무데이터 수집 - 재무상태표(BS) + 포괄손익계산서(IS/CIS)

    조회 우선순위:
    1. DART 사업보고서 문서 직접 파싱 (III.재무에 관한 사항 > 재무제표)
    2. fnlttSinglAcntAll.json API (문서 파싱 실패 시 폴백)
    """
    if years is None:
        years = ["2025", "2024", "2023"]

    result = {}

    # 1순위: 문서 파싱
    doc_result = get_financial_from_dart_document(corp_code, years)

    for year in years:
        doc_data = doc_result.get(year, {})
        if doc_data and any(not k.startswith("_") for k in doc_data):
            result[year] = doc_data
        else:
            # 2순위: API 폴백
            api_data = _get_financials_via_api(corp_code, year)
            if api_data and any(not k.startswith("_") for k in api_data):
                api_data["_source"] = "api"
                result[year] = api_data
                cnt = sum(1 for k in api_data if not k.startswith("_"))
                print(f"[DART] {year} (API 폴백): {cnt}개 계정 추출")
            else:
                print(f"[DART] {year}: 데이터 없음")
                result[year] = {}

    return result


# ─────────────────────────────────────────────
# 재무비율 계산
# ─────────────────────────────────────────────

def calculate_financial_ratios(financials: dict) -> dict:
    """재무비율 계산 (안정성, 수익성, 성장성)"""
    ratios = {}

    for year, data in financials.items():
        if not data or not any(not k.startswith("_") for k in data):
            ratios[year] = {}
            continue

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

    # 성장성 (전년 대비)
    sorted_years = sorted(financials.keys())
    for i in range(1, len(sorted_years)):
        curr_year = sorted_years[i]
        prev_year = sorted_years[i - 1]
        prev_revenue = financials[prev_year].get("매출액", 0)
        curr_revenue = financials[curr_year].get("매출액", 0)
        prev_net = financials[prev_year].get("당기순이익", 0)
        curr_net = financials[curr_year].get("당기순이익", 0)

        if ratios.get(curr_year) is None:
            continue
        if prev_revenue and prev_revenue > 0:
            ratios[curr_year]["매출성장률(%)"] = round(
                (curr_revenue - prev_revenue) / prev_revenue * 100, 2
            )
        if prev_net and prev_net != 0:
            ratios[curr_year]["순이익성장률(%)"] = round(
                (curr_net - prev_net) / abs(prev_net) * 100, 2
            )

    return ratios
