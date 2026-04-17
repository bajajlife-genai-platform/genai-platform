# Enterprise GenAI Platform - Implementation Walkthrough

## Summary

Built a complete, production-grade enterprise GenAI platform with **42 files** across a microservices architecture. The system is fully containerized and orchestrated via Docker Compose.

## Architecture

```
User → Angular Chat UI → LLM Gateway → Guardrails (input)
                                      → RAG Service → Embedding Service → pgvector
                                      → Local Ollama (llama3.2 inference)
                                      → Guardrails (output)
                                      → SSE Stream back to UI
```

## What Was Built

### Backend Microservices (Python/FastAPI)

| Service | Port | Key Features |
|---------|------|-------------|
| **LLM Gateway** | 8000 | Orchestrates full pipeline, SSE streaming, JWT auth, session management |
| **Guardrails** | 8001 | PII detection, prompt injection defense, toxic content blocking, config-driven policies |
| **RAG Service** | 8002 | Document ingestion, text chunking, pgvector similarity search, Redis caching |
| **Embedding Service** | 8003 | SentenceTransformers + OpenAI fallback, batch processing, GPU/CPU detection |

### Shared Utilities
- **`logger.py`** — Structured JSON logging across all services
- **`auth.py`** — JWT creation/validation with FastAPI dependency injection
- **`models.py`** — 15+ Pydantic models for consistent API contracts
- **`database.py`** — Async PostgreSQL connection pooling + Redis client with retry logic

### Frontend (Angular 18)
- Glassmorphic dark theme with ambient animated background orbs
- SSE streaming for token-by-token response rendering
- Document upload via drag & drop
- RAG context viewer with expandable source chunks
- Settings panel with model selection, RAG toggle, guardrails toggle
- Session sidebar with conversation history

### Infrastructure
- **`docker-compose.yml`** — Full orchestration of 7 services (4 backend + 1 frontend + PostgreSQL + Redis)
- **`k8s/deployment.yaml`** — Complete Kubernetes manifests with resource limits, probes, PVCs, and Ingress
- **`db-init.sql`** — PostgreSQL schema with pgvector, IVFFlat index, and 6 tables
- **`nginx.conf`** — Production Nginx with SPA routing, API proxy, SSE buffering disabled
- **`.github/workflows/ci-cd.yml`** — GitHub Actions pipeline for build/test/push

### Testing & Docs
- **Unit tests** covering guardrails (13 tests), RAG chunking, Pydantic models, JWT auth
- **API test script** (`test-api.sh`) with 8 test sections covering all endpoints
- **2 sample documents** for RAG ingestion testing
- **README.md** with architecture diagram, quick start, full API reference

## How to Run

```bash
cd genai-platform

# 1. Launch everything (Ollama will automatically pull llama3.2)
docker-compose up --build

# 2. Open browser
# http://localhost:4200 (Chat UI)
# http://localhost:8000/docs (API Swagger docs)
```

## Key Design Decisions

1. **SSE over WebSockets** — Simpler for streaming LLM tokens, compatible with all HTTP proxies
2. **Local AI Inference** — Removed external dependencies by using the `ollama` Docker image to serve LLMs locally on CPU/GPU.
3. **Fail-open guardrails** — If the guardrails service is down, requests still pass through (configurable)
4. **Separate embedding service** — Allows independent scaling of the GPU-heavy embedding workload
5. **Redis caching on RAG queries** — 5-minute TTL cache for repeated semantic searches
6. **Anonymous auth in dev mode** — No login required during development; JWT enforced in production
7. **pgvector IVFFlat index** — Approximate nearest neighbor for fast similarity search at scale
