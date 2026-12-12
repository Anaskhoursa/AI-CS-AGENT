from fastapi import FastAPI
from pydantic import BaseModel
from app.agent.graph import build_support_graph

app = FastAPI(title="Atlas E-Commerce Support Agent API", version="0.2.0")
support_graph = build_support_graph()


class ChatRequest(BaseModel):
    user_id: int = 1
    role: str = "customer"
    message: str


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/chat")
async def chat(req: ChatRequest):
    result = await support_graph.ainvoke(
        {
            "user_id": req.user_id,
            "user_role": req.role,
            "message": req.message,
            "intent_decision": None,
            "rag_context": None,
            "citations": [],
            "tool_output": None,
            "action_status": None,
            "pending_approval_id": None,
            "escalated_to_human": False,
            "final_response": "",
        }
    )
    return {
        "intent": result.get("intent_decision"),
        "action_status": result.get("action_status"),
        "pending_approval_id": result.get("pending_approval_id"),
        "escalated_to_human": result.get("escalated_to_human"),
        "citations": result.get("citations", []),
        "response": result.get("final_response"),
    }