# backend/app/agent/graph.py
from langgraph.graph import END, StateGraph

from app.agent.nodes import (
    classify_intent,
    create_ticket_node,
    general_info_node,
    generate_final_response,
    greeting_smalltalk_node,
    human_escalation_node,
    order_tracking_node,
    product_complaint_node,
    return_refund_request_node,
    unknown_unsupported_node,
)
from app.agent.state import AgentState

INTENT_NODES = [
    "greeting_smalltalk",
    "general_info",
    "order_tracking",
    "return_refund_request",
    "product_complaint",
    "create_ticket",
    "human_escalation",
    "unknown_unsupported",
]


def route_intent(state: AgentState) -> str:
    intent = (state.get("intent_decision") or {}).get("intent", "unknown_unsupported")
    return intent if intent in INTENT_NODES else "unknown_unsupported"


def build_support_graph():
    graph = StateGraph(AgentState)

    graph.add_node("classify_intent", classify_intent)
    graph.add_node("greeting_smalltalk", greeting_smalltalk_node)
    graph.add_node("general_info", general_info_node)
    graph.add_node("order_tracking", order_tracking_node)
    graph.add_node("return_refund_request", return_refund_request_node)
    graph.add_node("product_complaint", product_complaint_node)
    graph.add_node("create_ticket", create_ticket_node)
    graph.add_node("human_escalation", human_escalation_node)
    graph.add_node("unknown_unsupported", unknown_unsupported_node)
    graph.add_node("generate_final_response", generate_final_response)

    graph.set_entry_point("classify_intent")
    graph.add_conditional_edges(
        "classify_intent",
        route_intent,
        {name: name for name in INTENT_NODES},
    )

    for name in INTENT_NODES:
        graph.add_edge(name, "generate_final_response")

    graph.add_edge("generate_final_response", END)
    return graph.compile()
