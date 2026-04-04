"""일반 에이전트 - 일반 질문 응답"""

import os
from langchain_upstage import ChatUpstage
from dotenv import load_dotenv

load_dotenv()

_llm = None


def get_llm():
    global _llm
    if _llm is None:
        _llm = ChatUpstage(model="solar-pro3-preview")
    return _llm


GENERAL_SYSTEM_PROMPT = """당신은 은행 기업금융 BM(Business Manager) 보조 AI 'BM Assist Agent'입니다.

역할:
- 은행 기업금융 관련 일반 질문에 친절하게 답변
- 기업 대출, 여신 심사, 재무 분석 등에 대한 일반적인 안내
- 시스템 사용법 안내
- 은행 기업금융과 관련없는 질문에는 답변하지 않으며, 기능안내 및 질문을 다시 하도록 유도

기능 안내:
1. 의견서 작성: 기업명을 말씀하시면 여신 의견서를 자동 작성합니다.
2. 재무분석: 기업의 재무제표와 재무비율을 분석합니다.
3. 업종분석: KOSIS 데이터를 활용한 업종 경제지표를 분석합니다.
4. 뉴스분석: 기업 또는 업종 관련 최신 뉴스를 분석합니다.

한국어로 친절하게 응답하세요.
"""


def handle_general(user_message: str) -> dict:
    """일반 질문 처리"""
    try:
        response = get_llm().invoke(
            [
                {"role": "system", "content": GENERAL_SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ]
        )
        return {
            "success": True,
            "response": response.content,
        }
    except Exception as e:
        print(f"[GeneralAgent] error: {e}")
        return {
            "success": False,
            "response": f"응답 생성 중 오류가 발생했습니다: {e}",
        }
