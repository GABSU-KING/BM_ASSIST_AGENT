"""공공데이터포털 사업자등록상태 조회 도구"""

import os
import requests
from dotenv import load_dotenv

load_dotenv()

BIZ_STATUS_URL = "https://api.odcloud.kr/api/nts-businessman/v1/status"


def _get_biz_api_key() -> str:
    return os.getenv("BIZ_API_KEY", "")


STATUS_MAP = {
    "01": {"label": "계속사업자", "color": "green"},
    "02": {"label": "휴업자", "color": "yellow"},
    "03": {"label": "폐업자", "color": "red"},
}


def check_biz_status(biz_no: str) -> dict:
    """사업자등록번호로 사업자 상태 조회

    Args:
        biz_no: 사업자등록번호 (10자리, '-' 제거)

    Returns:
        dict: {status, label, color, tax_type, ...}
    """
    clean_biz_no = biz_no.replace("-", "").strip()

    if len(clean_biz_no) != 10:
        return {
            "status": "unknown",
            "label": "번호 오류",
            "color": "black",
            "message": "사업자등록번호는 10자리여야 합니다.",
        }

    params = {
        "serviceKey": _get_biz_api_key(),
        "returnType": "JSON",
    }
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    payload = {"b_no": [clean_biz_no]}

    try:
        resp = requests.post(BIZ_STATUS_URL, params=params, json=payload, headers=headers, timeout=10)

        if resp.status_code == 200:
            data = resp.json()
            items = data.get("data", [])

            if items:
                item = items[0]
                b_stt_cd = item.get("b_stt_cd", "")
                status_info = STATUS_MAP.get(b_stt_cd, {"label": "확인불가", "color": "black"})

                return {
                    "biz_no": clean_biz_no,
                    "status_code": b_stt_cd,
                    "label": status_info["label"],
                    "color": status_info["color"],
                    "tax_type": item.get("tax_type", ""),
                    "tax_type_cd": item.get("tax_type_cd", ""),
                    "end_dt": item.get("end_dt", ""),
                    "utcc_yn": item.get("utcc_yn", ""),
                    "invoice_apply_dt": item.get("invoice_apply_dt", ""),
                }

        return {
            "status": "error",
            "label": "조회실패",
            "color": "black",
            "message": f"API 응답 코드: {resp.status_code}",
        }

    except Exception as e:
        print(f"[BIZ] check_biz_status error: {e}")
        return {
            "status": "error",
            "label": "조회실패",
            "color": "black",
            "message": str(e),
        }


def format_biz_status(status: dict) -> str:
    """사업자 상태 정보를 텍스트로 포맷"""
    if status.get("status") == "error":
        return f"⚫ {status.get('message', '조회 실패')}"

    color_emoji = {
        "green": "🟢",
        "yellow": "🟡",
        "red": "🔴",
        "black": "⚫",
    }

    emoji = color_emoji.get(status.get("color", "black"), "⚫")
    return (
        f"{emoji} 사업자등록번호: {status.get('biz_no', '')}\n"
        f"   상태: {status.get('label', '')}\n"
        f"   과세유형: {status.get('tax_type', '')}"
    )
