# backend/app/rag/qdrant_rag.py
import logging
from collections import defaultdict
from dataclasses import dataclass

from fastembed import SparseTextEmbedding, TextEmbedding
from fastembed.common.model_description import ModelSource, PoolingType
from qdrant_client import QdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    MatchValue,
    PointStruct,
    SparseVector,
    SparseVectorParams,
    VectorParams,
)

from app.core.config import settings
from app.rag.chunker import PolicyChunk

logger = logging.getLogger(__name__)


@dataclass
class RetrievedEvidence:
    citation_id: str
    chunk_id: str
    source_file: str
    policy_section: str
    heading: str
    page_number: int
    text: str
    rrf_score: float


def _register_bge_m3() -> None:
    """Register BAAI/bge-m3 with fastembed if it isn't already supported."""
    supported = {m["model"] for m in TextEmbedding.list_supported_models()}
    if "BAAI/bge-m3" in supported:
        return
    logger.info("Registering BAAI/bge-m3 custom model with fastembed")
    TextEmbedding.add_custom_model(
        model="BAAI/bge-m3",
        pooling=PoolingType.CLS,
        normalization=True,
        sources=ModelSource(hf="BAAI/bge-m3"),
        dim=1024,
        model_file="onnx/model.onnx",
        additional_files=["onnx/model.onnx_data"],
    )


class QdrantHybridRAG:
    def __init__(
        self,
        qdrant_url: str = settings.QDRANT_URL,
        collection_name: str = settings.QDRANT_COLLECTION,
        dense_model_name: str = settings.EMBEDDING_MODEL_NAME,
        sparse_model_name: str = "Qdrant/bm25",
    ):
        self.client = QdrantClient(url=qdrant_url)
        self.collection_name = collection_name

        if dense_model_name == "BAAI/bge-m3":
            _register_bge_m3()

        self.dense_model = TextEmbedding(model_name=dense_model_name)
        self.sparse_model = SparseTextEmbedding(model_name=sparse_model_name)

        # Probe dense dimension once
        sample_vec = next(iter(self.dense_model.embed(["dimension probe"])))
        self.dense_dim = len(sample_vec)

    def ensure_collection(self) -> None:
        if self.client.collection_exists(self.collection_name):
            return
        logger.info(
            "Creating Qdrant collection '%s' (dim=%d)", self.collection_name, self.dense_dim
        )
        self.client.create_collection(
            collection_name=self.collection_name,
            vectors_config={
                "dense": VectorParams(size=self.dense_dim, distance=Distance.COSINE),
            },
            sparse_vectors_config={
                "bm25": SparseVectorParams(),
            },
        )

    def points_count(self) -> int:
        try:
            info = self.client.get_collection(self.collection_name)
            return int(info.points_count or 0)
        except Exception:
            return 0

    def index_chunks(self, chunks: list[PolicyChunk], batch_size: int = 32) -> int:
        self.ensure_collection()
        total = 0

        for start in range(0, len(chunks), batch_size):
            batch = chunks[start : start + batch_size]
            texts = [c.text for c in batch]

            dense_embeddings = list(self.dense_model.embed(texts))
            sparse_embeddings = list(self.sparse_model.embed(texts))

            points: list[PointStruct] = []
            for chunk, d_vec, s_vec in zip(batch, dense_embeddings, sparse_embeddings):
                # Deterministic numeric ID from chunk_id
                point_id = abs(hash(chunk.chunk_id)) % (10**12)
                points.append(
                    PointStruct(
                        id=point_id,
                        vector={
                            "dense": d_vec.tolist(),
                            "bm25": {
                                "indices": s_vec.indices.tolist(),
                                "values": s_vec.values.tolist(),
                            },
                        },
                        payload={
                            "chunk_id": chunk.chunk_id,
                            "source_file": chunk.source_file,
                            "policy_section": chunk.policy_section,
                            "heading": chunk.heading,
                            "page_number": chunk.page_number,
                            "text": chunk.text,
                        },
                    )
                )

            self.client.upsert(collection_name=self.collection_name, points=points)
            total += len(points)

        return total

    def hybrid_search_rrf(
        self,
        query: str,
        top_k: int = 5,
        candidate_k: int = 12,
        rrf_k: int = 60,
        policy_filter: str | None = None,
    ) -> list[RetrievedEvidence]:
        q_filter = None
        if policy_filter:
            q_filter = Filter(
                must=[FieldCondition(key="policy_section", match=MatchValue(value=policy_filter))]
            )

        dense_q = next(iter(self.dense_model.embed([query]))).tolist()
        sparse_q = next(iter(self.sparse_model.embed([query])))

        dense_hits = self.client.query_points(
            collection_name=self.collection_name,
            query=dense_q,
            using="dense",
            query_filter=q_filter,
            limit=candidate_k,
            with_payload=True,
        ).points

        sparse_hits = self.client.query_points(
            collection_name=self.collection_name,
            query=SparseVector(
                indices=sparse_q.indices.tolist(),
                values=sparse_q.values.tolist(),
            ),
            using="bm25",
            query_filter=q_filter,
            limit=candidate_k,
            with_payload=True,
        ).points

        scores: dict[str, float] = defaultdict(float)
        payload_by_id: dict[str, dict] = {}

        for rank, hit in enumerate(dense_hits, start=1):
            key = str(hit.id)
            payload_by_id[key] = hit.payload or {}
            scores[key] += 1.0 / (rrf_k + rank)

        for rank, hit in enumerate(sparse_hits, start=1):
            key = str(hit.id)
            payload_by_id[key] = hit.payload or {}
            scores[key] += 1.0 / (rrf_k + rank)

        ranked_ids = sorted(scores.keys(), key=lambda k: scores[k], reverse=True)[:top_k]

        results: list[RetrievedEvidence] = []
        for idx, pid in enumerate(ranked_ids, start=1):
            p = payload_by_id[pid]
            results.append(
                RetrievedEvidence(
                    citation_id=f"SRC-{idx}",
                    chunk_id=p.get("chunk_id", pid),
                    source_file=p.get("source_file", "unknown.pdf"),
                    policy_section=p.get("policy_section", "Policy"),
                    heading=p.get("heading", "Section"),
                    page_number=int(p.get("page_number", 0)),
                    text=p.get("text", ""),
                    rrf_score=round(scores[pid], 6),
                )
            )

        return results
