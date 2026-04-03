"""업종 분석 에이전트 - KSIC→민감유형→거시지표 분석

1단계: KSIC 업종 → 경제 민감 유형(C1~C8)으로 분류
2단계: 민감유형별 ECOS/KOSIS 거시지표 자동 조회
3단계: LLM이 유형 특성 + 지표 데이터를 종합 분석
"""

import os
from langchain_upstage import ChatUpstage
from dotenv import load_dotenv
from backend.tools.kosis_tool import get_industry_index, get_industry_production_index, format_kosis_table
from backend.tools.ecos_tool import get_indicators_for_types, format_indicators_table, TYPE_INDICATORS, INDICATOR_CONFIGS

load_dotenv()

llm = ChatUpstage(
    model="solar-pro3-preview",
    api_key=os.getenv("UPSTAGE_API_KEY", ""),
)

# ===== 민감유형 정의 =====

SENSITIVITY_TYPES = {
    "C1": {"name": "소비의존형", "desc": "소비심리·물가에 민감, 내수경기 영향이 큰 업종"},
    "C2": {"name": "금리의존형", "desc": "차입비중·PF 의존도가 높아 금리 변동에 민감한 업종"},
    "C3": {"name": "수출의존형", "desc": "환율·글로벌 경기에 민감, 해외 수요 의존도 높은 업종"},
    "C4": {"name": "원자재의존형", "desc": "유가·원자재 가격 변동에 원가 구조가 민감한 업종"},
    "C5": {"name": "투자/설비형", "desc": "경기선행지표·설비투자 사이클에 연동되는 업종"},
    "C6": {"name": "정책/규제형", "desc": "정부정책·규제 변화에 수익구조가 영향받는 업종"},
    "C7": {"name": "물류/운송형", "desc": "유가·무역량·물동량에 수익성이 좌우되는 업종"},
    "C8": {"name": "고정비부담형", "desc": "고정비 비중이 높아 매출 감소 시 수익 악화가 큰 업종"},
}

# ===== KSIC 대분류 → 민감유형 매핑 =====

KSIC_TO_SENSITIVITY = {
    "A": ["C4"],                # 농업, 임업 및 어업
    "B": ["C4"],                # 광업
    "C": ["C3", "C4", "C5"],   # 제조업
    "D": ["C6"],                # 전기, 가스, 증기
    "E": ["C6"],                # 수도, 하수 및 폐기물
    "F": ["C2", "C5", "C8"],   # 건설업
    "G": ["C1", "C8"],         # 도매 및 소매업
    "H": ["C4", "C7"],         # 운수 및 창고업
    "I": ["C1", "C8"],         # 숙박 및 음식점업
    "J": ["C5", "C6"],         # 정보통신업
    "K": ["C2"],                # 금융 및 보험업
    "L": ["C2", "C6"],         # 부동산업
    "M": ["C5"],                # 전문, 과학 및 기술 서비스업
    "N": ["C8"],                # 사업시설 관리
    "O": ["C6"],                # 공공행정
    "P": ["C6"],                # 교육 서비스업
    "Q": ["C6"],                # 보건업 및 사회복지
    "R": ["C1", "C8"],         # 예술, 스포츠 및 여가
    "S": ["C1", "C8"],         # 협회 및 단체, 수리 등
}

# KSIC 중분류(2자리) → 대분류 코드
MEDIUM_TO_MAJOR = {
    "01": "A", "02": "A", "03": "A",
    "05": "B", "06": "B", "07": "B", "08": "B",
    "10": "C", "11": "C", "12": "C", "13": "C", "14": "C", "15": "C", "16": "C", "17": "C", "18": "C",
    "19": "C", "20": "C", "21": "C", "22": "C", "23": "C", "24": "C", "25": "C", "26": "C", "27": "C",
    "28": "C", "29": "C", "30": "C", "31": "C", "32": "C", "33": "C", "34": "C",
    "35": "D", "36": "E", "37": "E", "38": "E", "39": "E",
    "41": "F", "42": "F", "45": "G", "46": "G", "47": "G",
    "49": "H", "50": "H", "51": "H", "52": "H", "53": "H",
    "55": "I", "56": "I",
    "58": "J", "59": "J", "60": "J", "61": "J", "62": "J", "63": "J",
    "64": "K", "65": "K", "66": "K", "68": "L",
    "70": "M", "71": "M", "72": "M", "73": "M",
    "74": "N", "75": "N", "76": "N",
    "84": "O", "85": "P", "86": "Q", "87": "Q",
    "90": "R", "91": "R", "94": "S", "95": "S", "96": "S",
}

# 업종명 → KOSIS 테이블 매핑 (기존 호환)
INDUSTRY_NAME_MAP = {
    "C": "제조업", "F": "건설업", "G": "도매업", "H": "운수업",
    "I": "서비스업", "J": "정보통신업", "K": "서비스업", "L": "서비스업",
}


def _resolve_sensitivity_types(industry_code: str) -> tuple[str, list[str]]:
    """업종코드에서 KSIC 대분류 → 민감유형 리스트를 결정"""
    code = str(industry_code).replace(" ", "")

    # 1글자 대분류 코드 (A~U)
    if len(code) == 1 and code.upper() in KSIC_TO_SENSITIVITY:
        return code.upper(), KSIC_TO_SENSITIVITY[code.upper()]

    # 2자리 이상이면 중분류 → 대분류
    if len(code) >= 2:
        mid = code[:2]
        major = MEDIUM_TO_MAJOR.get(mid, "")
        if major and major in KSIC_TO_SENSITIVITY:
            return major, KSIC_TO_SENSITIVITY[major]

    return "C", KSIC_TO_SENSITIVITY.get("C", ["C3", "C4", "C5"])


def _build_type_description(sensitivity_types: list[str]) -> str:
    """민감유형 설명 텍스트 생성"""
    lines = []
    for st in sensitivity_types:
        info = SENSITIVITY_TYPES.get(st, {})
        indicators = TYPE_INDICATORS.get(st, [])
        ind_names = [INDICATOR_CONFIGS[k]["name"] for k in indicators if k in INDICATOR_CONFIGS]
        lines.append(
            f"- **{st} {info.get('name', '')}**: {info.get('desc', '')}\n"
            f"  주요 지표: {', '.join(ind_names)}"
        )
    return "\n".join(lines)


SECTOR_ANALYSIS_PROMPT = """당신은 은행 기업금융 전문 산업 애널리스트입니다.
아래 제공된 데이터만 사용하여 정확히 아래 형식으로 작성하세요.
데이터가 없는 지표는 '데이터 없음'으로 표시하고, 가짜 데이터를 절대 생성하지 마세요.

아래 형식을 그대로 따르세요:

## 업종 정보
- 업종코드와 업종명을 표시 (제공된 값 그대로)

## 경제 민감 유형
- 해당 업종이 어떤 민감유형에 해당하는지 표시
- 각 유형의 특징을 1줄씩 설명

## 조회 경제지표
- 민감유형에 따라 조회한 경제지표 목록을 bullet으로 나열

## 경제지표 현황
- 제공된 ECOS/KOSIS 경제지표 데이터를 마크다운 표로 정리
- 각 표 아래에 핵심을 1~2줄로 기술

위 항목 외에 종합전망, 시사점, 추가 의견 등은 절대 생성하지 마세요.
"""


def analyze_sector(company_info: dict) -> dict:
    """업종 경제지표 분석 수행 (민감유형 기반)"""
    industry_name = company_info.get("industry_name", "")
    industry_code = company_info.get("industry_code", "")

    # 1단계: KSIC → 민감유형 결정
    major_code, sensitivity_types = _resolve_sensitivity_types(industry_code)
    type_desc = _build_type_description(sensitivity_types)

    # KOSIS용 업종명 결정
    kosis_name = INDUSTRY_NAME_MAP.get(major_code, "제조업")
    if industry_name:
        for key, val in {"제조": "제조업", "건설": "건설업", "도매": "도매업",
                         "소매": "소매업", "운수": "운수업", "정보": "정보통신업",
                         "통신": "정보통신업", "서비스": "서비스업"}.items():
            if key in industry_name:
                kosis_name = val
                break

    # 2단계: 유형별 ECOS 거시지표 조회
    ecos_indicators = get_indicators_for_types(sensitivity_types)
    ecos_table = format_indicators_table(ecos_indicators)

    # KOSIS 기존 업종 경제지표도 조회
    kosis_index = get_industry_index(kosis_name)
    kosis_production = get_industry_production_index(industry_code)
    index_table = format_kosis_table(kosis_index)
    production_table = format_kosis_table(kosis_production)

    # 3단계: LLM에 전달할 데이터 구성
    type_names = ", ".join(
        f"{st} {SENSITIVITY_TYPES[st]['name']}" for st in sensitivity_types
    )

    # 조회된 경제지표 목록
    indicator_list = []
    for st in sensitivity_types:
        for key in TYPE_INDICATORS.get(st, []):
            cfg = INDICATOR_CONFIGS.get(key)
            if cfg and cfg["name"] not in indicator_list:
                indicator_list.append(cfg["name"])

    data_summary = f"""[업종 정보]
업종코드: {industry_code}
업종명: {industry_name or kosis_name}
KSIC 대분류: {major_code}

[경제 민감 유형]
{type_desc}

[조회한 경제지표 목록]
{chr(10).join(f'- {name}' for name in indicator_list)}

[ECOS 거시경제지표 데이터]
{ecos_table}

[KOSIS 업종 경제지표]
{index_table}

[산업생산지수]
{production_table}

(위 데이터를 '업종 정보 → 민감유형 → 조회 경제지표 → 경제지표 현황' 순서로 정리하세요.)
"""

    rag_context = company_info.get("rag_context", "")
    if rag_context:
        data_summary += f"\n[업로드된 보고서 참고자료]\n{rag_context}\n"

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
        "industry_name": industry_name or kosis_name,
        "industry_code": industry_code,
        "major_code": major_code,
        "sensitivity_types": sensitivity_types,
        "analysis": analysis,
        "ecos_table": ecos_table,
        "index_table": index_table,
        "production_table": production_table,
    }
