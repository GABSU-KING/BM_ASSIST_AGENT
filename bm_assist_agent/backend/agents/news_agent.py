"""뉴스 분석 에이전트 - SerpAPI Google News 검색 및 분석"""

import os
from langchain_upstage import ChatUpstage
from dotenv import load_dotenv
from backend.tools.serp_tool import search_google_news, format_news_results

load_dotenv()

llm = ChatUpstage(
    model="solar-pro3-preview",
    api_key=os.getenv("UPSTAGE_API_KEY", ""),
)

NEWS_ANALYSIS_PROMPT = """당신은 은행 기업금융 BM 보조 AI입니다.
아래 뉴스 데이터를 분석하여 기업 또는 업종의 최근 동향을 요약해주세요.

분석 항목:
1. 주요 뉴스 요약 (핵심 5개)
2. 긍정적 신호 / 부정적 신호 분류
3. 은행 여신 관점에서의 시사점

마크다운 형식으로 정리해주세요.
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

    data_summary = f"""
검색 대상: {query}
기업명: {company_name}
업종: {industry_name}

{news_text}
"""

    try:
        response = llm.invoke([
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
