# Enterprise GenAI Platform

A production-grade, microservices-based Generative AI platform with modular architecture featuring Guardrails, RAG orchestration, Embedding services, and a ChatGPT-style UI.

## Architecture

```
┌──────────────────────────────────────────────────────────────┐
│                    Angular Chat UI (:4200)                   │
└──────────────┬───────────────────────────────┬───────────────┘
               │                               │
               ▼                               ▼
┌──────────────────────────┐    ┌──────────────────────────┐
│   LLM Gateway (:8000)    │    │   RAG Service (:8002)    │
│   /chat, /auth/token     │    │   /ingest, /query        │
└──────┬─────┬─────┬───────┘    └──────────┬───────────────┘
       │     │     │                       │
       ▼     │     ▼                       ▼
┌──────────┐ │ ┌──────────┐    ┌──────────────────────────┐
│Guardrails│ │ │ OpenAI / │    │  Embedding Service       │
│ (:8001)  │ │ │  vLLM    │    │  (:8003)                 │
└──────────┘ │ └──────────┘    └──────────────────────────┘
             │
             ▼
    ┌────────────────┐    ┌─────────────┐
    │  PostgreSQL    │    │    Redis    │
    │  + pgvector    │    │   Cache    │
    └────────────────┘    └─────────────┘
```

## Quick Start

### Prerequisites
- Docker & Docker Compose
- OpenAI API Key (or vLLM endpoint)

### 1. Configure Environment
```bash
cp .env.example .env
# Edit .env and set your OPENAI_API_KEY
```

### 2. Launch All Services
```bash
docker-compose up --build
```

### 3. Access the Application
- **Chat UI**: http://localhost:4200
- **API Gateway**: http://localhost:8000/docs
- **Guardrails**: http://localhost:8001/docs
- **RAG Service**: http://localhost:8002/docs
- **Embedding Service**: http://localhost:8003/docs

### 4. Upload a Document
Use the upload button in the Chat UI, or:
```bash
curl -X POST http://localhost:8002/ingest-documents \
  -F "file=@sample-data/insurance-ai-knowledge-base.txt"
```

### 5. Ask a Question
```bash
curl -X POST http://localhost:8000/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "How does AI improve claims processing?",
    "stream": false,
    "enable_rag": true,
    "enable_guardrails": true
  }'
```

## Project Structure

```
genai-platform/
├── backend/
│   ├── shared-utils/          # Common models, auth, logging, DB
│   ├── embedding-service/     # SentenceTransformers embeddings
│   ├── guardrails-service/    # Safety validation engine
│   ├── rag-service/           # Document ingestion & retrieval
│   └── llm-gateway/           # Central orchestrator
├── frontend/
│   └── chat-ui/               # Angular 18 application
├── infrastructure/
│   └── k8s/                   # Kubernetes manifests
├── scripts/
│   ├── db-init.sql            # Database initialization
│   └── test-api.sh            # API test suite
├── sample-data/               # Test documents
├── tests/                     # Unit tests
├── docker-compose.yml
└── .env
```

## Services

| Service | Port | Description |
|---------|------|-------------|
| LLM Gateway | 8000 | Central API router & orchestrator |
| Guardrails | 8001 | Input/output safety validation |
| RAG Service | 8002 | Document ingestion & semantic search |
| Embedding Service | 8003 | Text vectorization |
| Chat UI | 4200 | Angular frontend |
| PostgreSQL | 5432 | Vector + metadata storage |
| Redis | 6379 | Query cache |

## API Endpoints

### LLM Gateway (`:8000`)
- `POST /chat` — Send a message (streaming SSE or JSON)
- `POST /auth/token` — Get JWT token
- `GET /chat/sessions` — List chat sessions
- `GET /chat/sessions/{id}/messages` — Get session messages
- `GET /health` — Health check

### Guardrails (`:8001`)
- `POST /validate-input` — Validate user input
- `POST /validate-output` — Validate LLM output
- `GET /policies` — View active policies
- `GET /health` — Health check

### RAG Service (`:8002`)
- `POST /ingest-documents` — Upload & process a document
- `POST /query` — Semantic search
- `GET /documents` — List ingested documents
- `GET /health` — Health check

### Embedding Service (`:8003`)
- `POST /generate-embeddings` — Generate text embeddings
- `GET /health` — Health check

## Testing

### Run Unit Tests
```bash
cd backend && pip install pytest pytest-asyncio
python -m pytest ../tests/ -v
```

### Run API Tests
```bash
bash scripts/test-api.sh
```

## Configuration

All configuration is via environment variables in `.env`:

| Variable | Default | Description |
|----------|---------|-------------|
| `OPENAI_API_KEY` | — | Your OpenAI API key |
| `OPENAI_MODEL_NAME` | `gpt-4o-mini` | LLM model to use |
| `EMBEDDING_MODEL_NAME` | `all-MiniLM-L6-v2` | Embedding model |
| `RAG_CHUNK_SIZE` | `512` | Document chunk size |
| `RAG_TOP_K` | `5` | Number of retrieval results |
| `GUARDRAILS_ENABLED` | `true` | Enable safety checks |

## Deployment

### Kubernetes (OCP)
```bash
kubectl apply -f infrastructure/k8s/deployment.yaml
```

### CI/CD
GitHub Actions pipeline in `.github/workflows/ci-cd.yml` handles:
- Linting & testing
- Docker image builds
- Container registry push

## License
Internal — Bajaj Group Digital Division
