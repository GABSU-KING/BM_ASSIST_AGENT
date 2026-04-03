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
아래 제공된 뉴스 데이터만 근거로 답변하세요.

출력은 반드시 아래 세 섹션만 작성합니다. 그 이외의 문장(서론, 결론, 은행여신관점 시사점, 종합의견, 권고, 추가 해석, 기타 섹션)은 절대 쓰지 마세요.

## 1. 주요 뉴스 요약 (핵심 5개)
- 번호 1~5로 핵심만 1~2문장씩 요약
- 뉴스가 5개 미만이면 있는 만큼만 요약하고, 없으면 "관련 뉴스 없음" 한 줄만

## 2. 긍정적 신호 / 부정적 신호 분류
- **긍정적 신호**: bullet 목록 (없으면 "없음")
- **부정적 신호**: bullet 목록 (없으면 "없음")

## 3. 핵심정리
- 위 뉴스들을 종합하여 1~2줄로 핵심만 정리

위 세 섹션 외에 은행여신관점 시사점이나 다른 의견은 절대 생성하지 마세요.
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
