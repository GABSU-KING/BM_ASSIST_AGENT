"""뉴스 분석 에이전트 - SerpAPI Google News 검색 및 분석"""

import os
from langchain_upstage import ChatUpstage
from dotenv import load_dotenv
from backend.tools.serp_tool import search_google_news, format_news_results

load_dotenv()

_llm = None

def get_llm():
    global _llm
    if _llm is None:
        _llm = ChatUpstage(model="solar-pro3-preview")
    return _llm

NEWS_ANALYSIS_PROMPT = """당신은 은행 기업금융 BM 보조 AI입니다.
아래 제공된 뉴스 데이터만 근거로 분석하세요.

출력은 반드시 아래 세 섹션만 작성합니다. 서론, 결론, 은행여신관점 시사점, 종합의견, 기타 섹션은 절대 쓰지 마세요.

## 긍정적 신호
- 뉴스에서 확인된 긍정 요소를 bullet 목록으로 작성 (없으면 "없음")

## 부정적 신호
- 뉴스에서 확인된 부정 요소를 bullet 목록으로 작성 (없으면 "없음")

## 핵심 정리
뉴스 전체를 종합하여 1~2줄로 핵심만 작성

위 세 섹션 외에는 절대 작성하지 마세요.
"""


def analyze_news(company_info: dict) -> dict:
    """기업 관련 뉴스 검색 및 분석"""
    company_name = company_info.get("company_name", "")
    industry_name = company_info.get("industry_name", "")

    query = company_name if company_name else industry_name
    if not query:
        return {
            "success": False,
            "message": "검색할 기업명 또는 업종명이 없습니다.",
            "analysis": "",
            "news": [],
        }

    news = search_google_news(f"{query} 기업 경제", num_results=10)
    news_text = format_news_results(news)

    data_summary = f"""검색 대상: {query}
기업명: {company_name}
업종: {industry_name}

{news_text}

(답변은 '1. 주요 뉴스 요약', '2. 긍정적/부정적 신호', '3. 핵심정리' 세 항목만 작성.)
"""

    try:
        response = get_llm().invoke([
            {"role": "system", "content": NEWS_ANALYSIS_PROMPT},
            {"role": "user", "content": data_summary},
        ])
        analysis = response.content
    except Exception as e:
        print(f"[NewsAgent] LLM error: {e}")
        analysis = f"뉴스 분석 중 오류가 발생했습니다: {e}"

    return {
        "success": True,
        "query": query,
        "analysis": analysis,
        "news": news,
        "news_text": news_text,
    }
