"""SerpAPI 도구 - Google News 검색"""

import os
from serpapi import GoogleSearch
from dotenv import load_dotenv

load_dotenv()

SERPAPI_KEY = os.getenv("SERPAPI_KEY", "")


def search_google_news(query: str, num_results: int = 10) -> list[dict]:
    """Google News에서 기업/업종 관련 뉴스 검색

    Args:
        query: 검색어 (기업명 또는 업종명)
        num_results: 결과 수 (기본 10)

    Returns:
        list[dict]: 뉴스 결과 리스트
    """
    params = {
        "engine": "google_news",
        "q": query,
        "gl": "kr",
        "hl": "ko",
        "api_key": SERPAPI_KEY,
        "num": num_results,
    }

    try:
        search = GoogleSearch(params)
        results = search.get_dict()

        news_results = results.get("news_results", [])
        formatted = []

        for item in news_results[:num_results]:
            formatted.append({
                "title": item.get("title", ""),
                "link": item.get("link", ""),
                "source": item.get("source", {}).get("name", ""),
                "date": item.get("date", ""),
                "snippet": item.get("snippet", ""),
            })

        return formatted

    except Exception as e:
        print(f"[SERP] search_google_news error: {e}")
        return []


def search_google_web(query: str, num_results: int = 5) -> list[dict]:
    """Google 웹 검색 (보조 검색)"""
    params = {
        "engine": "google",
        "q": query,
        "gl": "kr",
        "hl": "ko",
        "api_key": SERPAPI_KEY,
        "num": num_results,
    }

    try:
        search = GoogleSearch(params)
        results = search.get_dict()

        organic = results.get("organic_results", [])
        formatted = []

        for item in organic[:num_results]:
            formatted.append({
                "title": item.get("title", ""),
                "link": item.get("link", ""),
                "snippet": item.get("snippet", ""),
            })

        return formatted

    except Exception as e:
        print(f"[SERP] search_google_web error: {e}")
        return []


def format_news_results(news: list[dict]) -> str:
    """뉴스 결과를 마크다운 형식으로 포맷"""
    if not news:
        return "관련 뉴스를 찾을 수 없습니다."

    output = "### 📰 관련 뉴스\n\n"
    for i, item in enumerate(news, 1):
        output += f"**{i}. {item['title']}**\n"
        output += f"   출처: {item['source']} | {item['date']}\n"
        if item.get("snippet"):
            output += f"   {item['snippet']}\n"
        if item.get("link"):
            output += f"   🔗 [기사 링크]({item['link']})\n"
        output += "\n"

    return output
