"""SerpAPI 도구 - Google News 검색"""

import os
from serpapi import GoogleSearch
from dotenv import load_dotenv

load_dotenv()


def _get_serpapi_key() -> str:
    return os.getenv("SERPAPI_KEY", "")


def _parse_date_within_year(date_str: str) -> bool:
    """뉴스 날짜 문자열이 최근 1년 이내인지 판별"""
    if not date_str:
        return False

    s = date_str.lower().strip()

    # "X year(s) ago" 패턴 → 1년 초과 제외
    if "year" in s:
        try:
            years = int(s.split()[0])
            return years < 1
        except Exception:
            return False

    # 나머지(hour/day/week/month ago, 또는 실제 날짜 문자열)는 1년 이내로 간주
    return True


def search_google_news(query: str, num_results: int = 10) -> list[dict]:
    """Google News에서 기업/업종 관련 뉴스 검색 (최근 1년, 정확한 기업명)

    Args:
        query: 검색어 (기업명 - 정확히 일치하는 기사만 검색)
        num_results: 결과 수 (기본 10)

    Returns:
        list[dict]: 뉴스 결과 리스트 (최근 1년 이내)
    """
    params = {
        "engine": "google_news",
        "q": f'"{query}"',   # 정확한 기업명 일치 검색
        "gl": "kr",
        "hl": "ko",
        "tbs": "qdr:y",      # 최근 1년 이내
        "api_key": _get_serpapi_key(),
        "num": num_results,
    }

    try:
        search = GoogleSearch(params)
        results = search.get_dict()

        news_results = results.get("news_results", [])
        formatted = []

        for item in news_results[:num_results]:
            date_str = item.get("date", "")
            # 날짜 이중 필터링 (API 파라미터 + 날짜 문자열 파싱)
            if not _parse_date_within_year(date_str):
                continue
            formatted.append({
                "title": item.get("title", ""),
                "link": item.get("link", ""),
                "source": item.get("source", {}).get("name", ""),
                "date": date_str,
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
        "api_key": _get_serpapi_key(),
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
