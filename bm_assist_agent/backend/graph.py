"""LangGraph 워크플로우 - BM Assist Agent 에이전트 오케스트레이션"""

from typing import TypedDict, Literal
from langgraph.graph import StateGraph, END

from backend.agents.intent_agent import classify_intent
from backend.agents.company_agent import extract_company_info, apply_selected_candidate
from backend.agents.financial_agent import analyze_financials
from backend.agents.sector_agent import analyze_sector
from backend.agents.opinion_agent import generate_opinion
from backend.agents.news_agent import analyze_news
from backend.agents.general_agent import handle_general


class AgentState(TypedDict):
    user_message: str
    intent: str
    company_info: dict
    financial_result: dict
    sector_result: dict
    opinion_result: dict
    news_result: dict
    general_result: dict
    final_response: str
    agent_path: list[str]
    need_company_input: bool


def intent_node(state: AgentState) -> dict:
    """의도 분류 노드"""
    intent = classify_intent(state["user_message"])
    return {
        "intent": intent,
        "agent_path": state.get("agent_path", []) + ["intent_agent"],
    }


def company_node(state: AgentState) -> dict:
    """기업 정보 추출 노드"""
    company_info = extract_company_info(state["user_message"])

    need_input = False
    if state["intent"] != "general" and not company_info.get("dart_found", False):
        if company_info.get("company_name"):
            need_input = True

    return {
        "company_info": company_info,
        "need_company_input": need_input,
        "agent_path": state.get("agent_path", []) + ["company_agent"],
    }


def financial_node(state: AgentState) -> dict:
    """재무분석 노드"""
    result = analyze_financials(state.get("company_info", {}))
    return {
        "financial_result": result,
        "final_response": result.get("analysis", ""),
        "agent_path": state.get("agent_path", []) + ["financial_agent"],
    }


def sector_node(state: AgentState) -> dict:
    """업종분석 노드"""
    result = analyze_sector(state.get("company_info", {}))
    return {
        "sector_result": result,
        "final_response": result.get("analysis", ""),
        "agent_path": state.get("agent_path", []) + ["sector_agent"],
    }


def opinion_node(state: AgentState) -> dict:
    """의견서 작성 노드 (financial + sector 결과 종합)"""
    result = generate_opinion(state.get("company_info", {}))
    return {
        "opinion_result": result,
        "final_response": result.get("opinion", ""),
        "agent_path": state.get("agent_path", []) + ["financial_agent", "sector_agent", "opinion_agent"],
    }


def news_node(state: AgentState) -> dict:
    """뉴스분석 노드"""
    result = analyze_news(state.get("company_info", {}))
    return {
        "news_result": result,
        "final_response": result.get("analysis", ""),
        "agent_path": state.get("agent_path", []) + ["news_agent"],
    }


def general_node(state: AgentState) -> dict:
    """일반 응답 노드"""
    result = handle_general(state["user_message"])
    return {
        "general_result": result,
        "final_response": result.get("response", ""),
        "agent_path": state.get("agent_path", []) + ["general_agent"],
    }


def route_after_intent(state: AgentState) -> Literal["company_node", "general_node"]:
    if state["intent"] == "general":
        return "general_node"
    return "company_node"


def route_after_company(state: AgentState) -> Literal["opinion_node", "financial_node", "sector_node", "news_node"]:
    intent = state["intent"]
    if intent == "opinion":
        return "opinion_node"
    elif intent == "financial":
        return "financial_node"
    elif intent == "sector":
        return "sector_node"
    elif intent == "news":
        return "news_node"
    return "financial_node"


def build_graph() -> StateGraph:
    """LangGraph 워크플로우 빌드"""
    workflow = StateGraph(AgentState)

    workflow.add_node("intent_node", intent_node)
    workflow.add_node("company_node", company_node)
    workflow.add_node("financial_node", financial_node)
    workflow.add_node("sector_node", sector_node)
    workflow.add_node("opinion_node", opinion_node)
    workflow.add_node("news_node", news_node)
    workflow.add_node("general_node", general_node)

    workflow.set_entry_point("intent_node")

    workflow.add_conditional_edges(
        "intent_node",
        route_after_intent,
        {
            "company_node": "company_node",
            "general_node": "general_node",
        },
    )

    workflow.add_conditional_edges(
        "company_node",
        route_after_company,
        {
            "opinion_node": "opinion_node",
            "financial_node": "financial_node",
            "sector_node": "sector_node",
            "news_node": "news_node",
        },
    )

    workflow.add_edge("financial_node", END)
    workflow.add_edge("sector_node", END)
    workflow.add_edge("opinion_node", END)
    workflow.add_edge("news_node", END)
    workflow.add_edge("general_node", END)

    return workflow.compile()


graph = build_graph()


def run_agent(user_message: str, company_override: dict = None) -> dict:
    """에이전트 워크플로우 실행 (전체 파이프라인)"""
    initial_state: AgentState = {
        "user_message": user_message,
        "intent": "",
        "company_info": company_override or {},
        "financial_result": {},
        "sector_result": {},
        "opinion_result": {},
        "news_result": {},
        "general_result": {},
        "final_response": "",
        "agent_path": [],
        "need_company_input": False,
    }

    result = graph.invoke(initial_state)

    return {
        "response": result.get("final_response", ""),
        "intent": result.get("intent", ""),
        "company_info": result.get("company_info", {}),
        "agent_path": result.get("agent_path", []),
        "need_company_input": result.get("need_company_input", False),
        "financial_result": result.get("financial_result", {}),
        "sector_result": result.get("sector_result", {}),
        "opinion_result": result.get("opinion_result", {}),
        "news_result": result.get("news_result", {}),
    }


def run_lookup(user_message: str) -> dict:
    """빠른 조회: intent 분류 + company 정보만 추출 (분석 없이)"""
    intent = classify_intent(user_message)
    company_info = {}
    need_company_input = False
    candidates = []

    if intent != "general":
        company_info = extract_company_info(user_message)
        candidates = company_info.pop("candidates", [])
        if candidates:
            need_company_input = False  # 후보 선택 대기
        elif not company_info.get("dart_found", False) and company_info.get("company_name"):
            need_company_input = True

    return {
        "intent": intent,
        "company_info": company_info,
        "agent_path": ["intent_agent"] + (["company_agent"] if intent != "general" else []),
        "need_company_input": need_company_input,
        "candidates": candidates,
    }


def run_analysis(user_message: str, intent: str, company_info: dict) -> dict:
    """분석만 실행 (intent/company는 이미 완료된 상태)"""
    from backend.tools.biz_status_tool import check_biz_status
    from backend.tools.rag_store import get_rag_context

    biz_no = company_info.get("biz_number", "")
    biz_status = company_info.get("biz_status", {})
    if biz_no and (not biz_status or biz_status.get("label") in ("미조회", None, "")):
        company_info["biz_status"] = check_biz_status(biz_no)

    # RAG: 업로드된 문서가 있으면 컨텍스트 주입
    company_name = company_info.get("company_name", "")
    rag_context = get_rag_context(company_name) if company_name else ""
    if rag_context:
        company_info["rag_context"] = rag_context
        print(f"[RAG] context loaded for '{company_name}' ({len(rag_context)} chars)")

    state: AgentState = {
        "user_message": user_message,
        "intent": intent,
        "company_info": company_info,
        "financial_result": {},
        "sector_result": {},
        "opinion_result": {},
        "news_result": {},
        "general_result": {},
        "final_response": "",
        "agent_path": ["intent_agent", "company_agent"],
        "need_company_input": False,
    }

    if intent == "opinion":
        result = opinion_node(state)
    elif intent == "financial":
        result = financial_node(state)
    elif intent == "sector":
        result = sector_node(state)
    elif intent == "news":
        result = news_node(state)
    else:
        result = general_node(state)

    state.update(result)

    return {
        "response": state.get("final_response", ""),
        "intent": intent,
        "company_info": company_info,
        "agent_path": state.get("agent_path", []),
        "need_company_input": False,
        "financial_result": state.get("financial_result", {}),
        "sector_result": state.get("sector_result", {}),
        "opinion_result": state.get("opinion_result", {}),
        "news_result": state.get("news_result", {}),
    }
