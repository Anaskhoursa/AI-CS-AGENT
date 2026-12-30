# backend/app/rag/generator.py
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq
from pydantic import BaseModel, Field

from app.core.config import settings
from app.rag.qdrant_rag import RetrievedEvidence


class SourceReference(BaseModel):
    citation_id: str
    source_file: str
    policy_section: str
    heading: str
    page_number: int


class GroundedRAGAnswer(BaseModel):
    answer: str = Field(
        description="Answer in the requested language using ONLY the provided evidence with [SRC-X] tags."
    )
    has_sufficient_evidence: bool = Field(
        description="False if the retrieved chunks do not answer the question."
    )
    citations: list[SourceReference] = Field(
        description="List of source references cited in the answer."
    )


def _no_evidence_message(language: str) -> str:
    return {
        "en": "I could not find relevant information in the company policy documents to answer this question.",
        "fr": "Je n'ai pas trouvé d'informations pertinentes dans les documents de politique de l'entreprise pour répondre à cette question.",
        "darija": "Ma lqitch chi ma3louma f wata2iq dyal siyasat charika katjaweb 3la had sou2al.",
    }.get(language, "I could not find relevant policy documentation to answer this.")


async def generate_cited_answer(
    question: str,
    evidence: list[RetrievedEvidence],
    language: str = "en",
) -> GroundedRAGAnswer:
    if not evidence:
        return GroundedRAGAnswer(
            answer=_no_evidence_message(language),
            has_sufficient_evidence=False,
            citations=[],
        )

    llm = ChatGroq(
        api_key=settings.GROQ_API_KEY,
        model_name=settings.GROQ_MODEL_NAME,
        temperature=0.0,
    ).with_structured_output(GroundedRAGAnswer)

    formatted_blocks = "\n\n".join(
        f"[{item.citation_id}] File: {item.source_file} | Policy: {item.policy_section} | "
        f"Section: {item.heading} | Page: {item.page_number}\n{item.text}"
        for item in evidence
    )

    system_prompt = (
        "You are a strict policy compliance assistant. Answer ONLY using the EVIDENCE blocks below.\n"
        f"Respond in language code '{language}' ('en' = English, 'fr' = French, 'darija' = Moroccan Darija).\n"
        "Rules:\n"
        "1. Every factual claim must include an inline tag like [SRC-1] matching the evidence block ID.\n"
        "2. If the evidence does NOT answer the user's question, set has_sufficient_evidence=false and clearly "
        "state what is missing without guessing or using outside knowledge.\n"
        "3. Populate `citations` with metadata only for the [SRC-X] IDs actually used."
    )

    return await llm.ainvoke(
        [
            SystemMessage(content=system_prompt),
            HumanMessage(content=f"Question: {question}\n\nEVIDENCE:\n{formatted_blocks}"),
        ]
    )
