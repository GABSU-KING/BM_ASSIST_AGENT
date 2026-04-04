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


NO_NEWS_MESSAGE = """## 긍정적 신호
- 없음

## 부정적 신호
- 없음

## 핵심 정리
최근 1년 이내 해당 기업명이 정확히 포함된 뉴스 기사를 찾을 수 없습니다. 기업명을 다시 확인하시거나, 언론 노출이 적은 기업일 수 있습니다."""


def analyze_news(company_info: dict) -> dict:
    """기업 관련 뉴스 검색 및 분석 (최근 1년, 정확한 기업명 검색)"""
    company_name = company_info.get("company_name", "")
    industry_name = company_info.get("industry_name", "")

    query = company_name if company_name else industry_name
    if not query:
        return {
            "success": False,
            "message": "검색할 기업명이 없습니다.",
            "analysis": NO_NEWS_MESSAGE,
            "news": [],
        }

    # 정확한 기업명으로만 검색 (키워드 추가 없음)
    news = search_google_news(query, num_results=10)
    news_text = format_news_results(news)

    # 뉴스가 없으면 친절하게 안내
    if not news:
        return {
            "success": True,
            "query": query,
            "analysis": NO_NEWS_MESSAGE,
            "news": [],
            "news_text": f"최근 1년 이내 '{query}' 관련 뉴스를 찾을 수 없습니다.",
        }

    data_summary = f"""검색 대상: {query}
기업명: {company_name}
업종: {industry_name}

{news_text}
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
