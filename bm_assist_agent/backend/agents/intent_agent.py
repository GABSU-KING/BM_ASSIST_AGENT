"""의도 분류 에이전트 - 사용자 질문의 의도를 분류"""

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

INTENT_SYSTEM_PROMPT = """당신은 은행 기업금융 BM(Business Manager) 보조 AI입니다.
사용자의 질문을 분석하여 다음 중 하나의 의도로 분류하세요.

의도 카테고리:
1. opinion - 여신 의견서 작성 요청 (대출 심사 의견서, 기업 평가)
2. financial - 재무분석 요청 (재무제표, 재무비율, 재무현황)
3. sector - 업종/산업 경제지표 분석 요청
4. news - 뉴스 분석 요청 (기업 또는 업종 관련 뉴스)
5. general - 일반적인 질문 또는 위 카테고리에 해당하지 않는 경우

반드시 아래 형식으로만 응답하세요:
INTENT: [카테고리]

예시:
- "삼성전자 의견서 작성해줘" → INTENT: opinion
- "현대자동차 재무분석해줘" → INTENT: financial
- "반도체 업종 경제지표" → INTENT: sector
- "SK하이닉스 최근 뉴스" → INTENT: news
- "안녕하세요" → INTENT: general
"""


def classify_intent(user_message: str) -> str:
    """사용자 메시지의 의도를 분류

    Returns:
        str: 'opinion', 'financial', 'sector', 'news', 'general' 중 하나
    """
    try:
        response = get_llm().invoke([
            {"role": "system", "content": INTENT_SYSTEM_PROMPT},
            {"role": "user", "content": user_message},
        ])

        result = response.content.strip()

        for intent in ["opinion", "financial", "sector", "news", "general"]:
            if intent in result.lower():
                return intent

        return "general"

    except Exception as e:
        print(f"[IntentAgent] error: {e}")
        return "general"
