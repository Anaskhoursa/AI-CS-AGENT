from dataclasses import dataclass

from backend.app.rag.qdrant_rag import HybridQdrantStore
from qdrant_client import models


@dataclass
class RetrievedEvidence:
    chunk_id: str
    text: str
    score: float
    source_file: str
    section_title: str
    page_number: int


class HybridRRFRetriever:
    def __init__(self, store: HybridQdrantStore) -> None:
        self.store = store

    def retrieve(
        self,
        query: str,
        top_k: int = 4,
        prefetch_limit: int = 12,
        source_file: str | None = None,
    ) -> list[RetrievedEvidence]:
        query_filter = None
        if source_file:
            query_filter = models.Filter(
                must=[
                    models.FieldCondition(
                        key="source_file",
                        match=models.MatchValue(value=source_file),
                    )
                ]
            )

        q_dense = next(self.store.dense_model.embed([query])).tolist()
        q_bm25_raw = next(self.store.bm25_model.query_embed([query]))
        q_bm25 = models.SparseVector(
            indices=q_bm25_raw.indices.tolist(),
            values=q_bm25_raw.values.tolist(),
        )

        results = self.store.client.query_points(
            collection_name=self.store.collection_name,
            prefetch=[
                models.Prefetch(
                    query=q_dense,
                    using="dense",
                    limit=prefetch_limit,
                    filter=query_filter,
                ),
                models.Prefetch(
                    query=q_bm25,
                    using="bm25",
                    limit=prefetch_limit,
                    filter=query_filter,
                ),
            ],
            query=models.FusionQuery(fusion=models.Fusion.RRF),
            limit=top_k,
            with_payload=True,
        )

        evidences: list[RetrievedEvidence] = []
        for pt in results.points:
            payload = pt.payload or {}
            evidences.append(
                RetrievedEvidence(
                    chunk_id=payload.get("chunk_id", str(pt.id)),
                    text=payload.get("text", ""),
                    score=float(pt.score or 0.0),
                    source_file=payload.get("source_file", "unknown"),
                    section_title=payload.get("section_title", "General"),
                    page_number=int(payload.get("page_number", 1)),
                )
            )
        return evidences
