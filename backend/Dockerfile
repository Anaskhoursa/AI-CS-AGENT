# Stage 1: Builder
FROM python:3.11.18 AS builder

WORKDIR /build
RUN apt-get update && apt-get install -y --no-install-recommends build-essential && rm -rf /var/lib/apt/lists/*

COPY pyproject.toml .
RUN pip install --no-cache-dir --prefix=/install .

# Stage 2: Runtime
FROM python:3.11-slim AS runtime

WORKDIR /app

RUN groupadd -r appuser && useradd -r -g appuser appuser

COPY --from=builder /install /usr/local
COPY ./app /app/app
COPY ./data /app/data
COPY ./scripts /app/scripts

# Cache dirs owned by appuser — BEFORE the volume mount, so first creation inherits it
RUN mkdir -p /app/.cache/huggingface /app/.cache/fastembed \
 && chown -R appuser:appuser /app /app/.cache
ENV HF_HOME=/app/.cache/huggingface
ENV FASTEMBED_CACHE_PATH=/app/.cache/fastembed

USER appuser

# Warm the models at BUILD time so the container starts with caches populated.
# This makes the first request fast and avoids HF download at runtime.
RUN python -c "\
from fastembed import TextEmbedding, SparseTextEmbedding; \
from fastembed.common.model_description import ModelSource, PoolingType; \
supported = {m['model'] for m in TextEmbedding.list_supported_models()}; \
('BAAI/bge-m3' not in supported) and TextEmbedding.add_custom_model(\
    model='BAAI/bge-m3', pooling=PoolingType.CLS, normalization=True, \
    sources=ModelSource(hf='BAAI/bge-m3'), dim=1024, \
    model_file='onnx/model.onnx', additional_files=['onnx/model.onnx_data']); \
TextEmbedding(model_name='BAAI/bge-m3'); \
SparseTextEmbedding(model_name='Qdrant/bm25'); \
print('Models warmed.')"

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')" || exit 1

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]