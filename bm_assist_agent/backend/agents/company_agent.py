"""기업 정보 추출 에이전트 - 기업명, 사업자번호, 업종 추출 + DART 후보 검색"""

import os
from langchain_upstage import ChatUpstage
from dotenv import load_dotenv
from backend.tools.dart_tool import search_company, search_company_candidates, get_company_overview
from backend.tools.biz_status_tool import check_biz_status

load_dotenv()

_llm = None

def get_llm():
    global _llm
    if _llm is None:
        _llm = ChatUpstage(model="solar-pro3-preview")
    return _llm

COMPANY_EXTRACT_PROMPT = """당신은 은행 BM 보조 AI입니다.
사용자의 질문에서 기업 관련 정보를 추출하세요.

추출할 정보:
1. company_name: 기업명 (없으면 "")
2. biz_number: 사업자등록번호 (없으면 "")
3. industry_name: 업종명 (없으면 "")
4. industry_code: 업종코드 (없으면 "")

반드시 아래 형식으로만 응답하세요:
COMPANY_NAME: [기업명]
BIZ_NUMBER: [사업자등록번호]
INDUSTRY_NAME: [업종명]
INDUSTRY_CODE: [업종코드]

예시:
- "삼성전자 의견서 작성해줘"
COMPANY_NAME: 삼성전자
BIZ_NUMBER:
INDUSTRY_NAME:
INDUSTRY_CODE:
"""


def extract_company_info(user_message: str) -> dict:
    """사용자 메시지에서 기업 정보 추출 및 DART/공공데이터 조회

    Returns:
        dict: company_info + dart_found, candidates (후보가 여러 개인 경우)
    """
    try:
        response = get_llm().invoke([
            {"role": "system", "content": COMPANY_EXTRACT_PROMPT},
            {"role": "user", "content": user_message},
        ])

        result = response.content.strip()
        info = _parse_company_response(result)

        if info["company_name"]:
            candidates = search_company_candidates(info["company_name"], max_results=10)

            if len(candidates) == 1:
                _apply_dart_info(info, candidates[0])
            elif len(candidates) > 1:
                exact = [c for c in candidates if c["corp_name"] == info["company_name"]]
                if len(exact) == 1:
                    _apply_dart_info(info, exact[0])
                else:
                    info["dart_found"] = False
                    info["candidates"] = candidates
                    info["biz_status"] = {"color": "black", "label": "미조회"}
                    return info
            else:
                info["dart_found"] = False

        if info.get("biz_number"):
            info["biz_status"] = check_biz_status(info["biz_number"])
        else:
            info["biz_status"] = {"color": "black", "label": "미조회"}

        return info

    except Exception as e:
        print(f"[CompanyAgent] error: {e}")
        return {
            "company_name": "",
            "biz_number": "",
            "industry_name": "",
            "industry_code": "",
            "dart_found": False,
            "biz_status": {"color": "black", "label": "오류"},
        }


def apply_selected_candidate(info: dict, candidate: dict) -> dict:
    """사용자가 후보 중 하나를 선택했을 때 상세 정보를 적용"""
    _apply_dart_info(info, candidate)

    if info.get("biz_number"):
        info["biz_status"] = check_biz_status(info["biz_number"])
    else:
        info["biz_status"] = {"color": "black", "label": "미조회"}

    info.pop("candidates", None)
    return info


def _apply_dart_info(info: dict, dart_entry: dict):
    """DART 검색 결과를 info dict에 적용"""
    info["corp_code"] = dart_entry.get("corp_code", "")
    info["stock_code"] = dart_entry.get("stock_code", "")
    info["dart_found"] = True
    info["company_name"] = dart_entry.get("corp_name", info["company_name"])

    overview = get_company_overview(info["corp_code"])
    if overview:
        info["ceo_nm"] = overview.get("ceo_nm", "")
        info["est_dt"] = overview.get("est_dt", "")
        info["adres"] = overview.get("adres", "")
        info["hm_url"] = overview.get("hm_url", "")
        if not info["biz_number"] and overview.get("bizr_no"):
            info["biz_number"] = overview["bizr_no"]
        if not info["industry_code"]:
            info["industry_code"] = overview.get("induty_code", "")


def _parse_company_response(text: str) -> dict:
    """LLM 응답 파싱"""
    info = {
        "company_name": "",
        "biz_number": "",
        "industry_name": "",
        "industry_code": "",
    }

    for line in text.split("\n"):
        line = line.strip()
        if line.startswith("COMPANY_NAME:"):
            info["company_name"] = line.split(":", 1)[1].strip()
        elif line.startswith("BIZ_NUMBER:"):
            info["biz_number"] = line.split(":", 1)[1].strip()
        elif line.startswith("INDUSTRY_NAME:"):
            info["industry_name"] = line.split(":", 1)[1].strip()
        elif line.startswith("INDUSTRY_CODE:"):
            info["industry_code"] = line.split(":", 1)[1].strip()

    return info
