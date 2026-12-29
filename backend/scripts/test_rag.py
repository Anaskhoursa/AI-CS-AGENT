import asyncio
import sys
from pathlib import Path
from dotenv import load_dotenv

BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent

# Load .env from project root before importing app modules
load_dotenv(ROOT_DIR / ".env")

if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.rag.chunker import chunk_policy_pdf
from app.rag.generator import generate_cited_answer
from app.rag.qdrant_rag import QdrantHybridRAG


def _find_pdf() -> Path:
    for candidate in [
        BACKEND_DIR / "data" / "company_policies.pdf",
        ROOT_DIR / "data" / "company_policies.pdf",
        Path("/app/data/company_policies.pdf"),
    ]:
        if candidate.exists():
            return candidate
    raise FileNotFoundError("company_policies.pdf not found in data/ directories")


async def main():
    pdf_path = _find_pdf()
    chunks = chunk_policy_pdf(str(pdf_path))
    print(f"Created {len(chunks)} structure-aware chunks.")

    rag = QdrantHybridRAG()
    indexed = rag.index_chunks(chunks)
    print(f"Indexed {indexed} chunks into Qdrant collection '{rag.collection_name}'.")
    print(f"Collection points_count: {rag.points_count()}")

    for q, lang in [
        ("How many days do I have for a return or refund, and are sale items eligible?", "en"),
        ("Comment mes données personnelles et cartes bancaires sont-elles protégées ?", "fr"),
        ("Ila kount baghi n3ref 3la chi haja makaynach f policy bhal garantie 10 snin ach ghaygoul?", "darija"),
    ]:
        hits = rag.hybrid_search_rrf(query=q, top_k=4)
        res = await generate_cited_answer(question=q, evidence=hits, language=lang)
        print("\n---")
        print("Q:", q)
        print("Hits:", len(hits))
        print("Has evidence:", res.has_sufficient_evidence)
        print("Answer:", res.answer)
        print("Citations:", [c.model_dump() for c in res.citations])


if __name__ == "__main__":
    asyncio.run(main())