# System Architecture Diagrams

This document contains updated diagrams representing the Interpres system architecture as of Task 10 (Scholarly Knowledge Base).

## 1. System Context (C4 Model)

High-level view of the system components and their interactions.

```mermaid
C4Context
    title System Context Diagram for Interpres

    Person(user, "Scholar", "A researcher translating medieval manuscripts.")
    
    System_Boundary(interpres, "Interpres Platform") {
        System(frontend, "Frontend (Next.js)", "Web interface for uploading images, managing libraries, and viewing translations.")
        System(api, "Backend API (FastAPI)", "REST API for handling requests, authentication, and orchestration.")
        System(worker, "Async Worker (Celery)", "Background processes for OCR, Embeddings, and LLM logical.")
    }

    System_Ext(gemini, "Gemini API", "External LLM & Embedding provider.")
    System_Ext(db, "PostgreSQL", "Primary data store (Users, Jobs, Translations).")
    System_Ext(redis, "Redis", "Message broker for Celery queues.")
    System_Ext(chroma, "ChromaDB", "Vector database for Knowledge Base RAG.")

    Rel(user, frontend, "Uses")
    Rel(frontend, api, "API Calls (JSON/Multipart)")
    Rel(api, db, "Reads/Writes")
    Rel(api, redis, "Enqueues Tasks")
    Rel(api, chroma, "Queries Context (RAG)")
    
    Rel(redis, worker, "Triggers Tasks")
    Rel(worker, db, "Updates Job Status")
    Rel(worker, chroma, "Writes Embeddings")
    Rel(worker, gemini, "Generates Text & Embeddings")
```

## 2. RAG Knowledge Base Pipeline

Sequence diagram showing how documents are uploaded, processed, and used in translation.

```mermaid
sequenceDiagram
    participant U as Scholar
    participant FE as Frontend
    participant API as Backend API
    participant DB as PostgreSQL
    participant Q as Redis Queue
    participant W as Celery Worker
    participant G as Gemini API
    participant V as ChromaDB

    Note over U, V: Phase 1: Ingestion (Upload to Library)
    U->>FE: Upload PDF/Text
    FE->>API: POST /collections/{id}/documents
    API->>DB: Create CollectionDocument (status="pending")
    API->>Q: Enqueue embed_document_task
    API-->>FE: 202 Accepted
    
    Q->>W: Consumes Task
    W->>DB: Get Document Info & User API Key
    W->>W: Extract Text (PyPDF/Text)
    W->>W: Chunk Text (1500 chars)
    W->>G: Generate Embeddings
    G-->>W: Vectors
    W->>V: Store Vectors (Collection-Specific)
    W->>DB: Update Status -> "Complete"

    Note over U, V: Phase 2: Retrieval (Translation)
    U->>FE: Start Translation (Select Collections)
    FE->>API: POST /pipeline/run
    API->>DB: Get User's Enabled Collections
    API->>V: Query (Question + User Collections)
    V-->>API: Relevant Context Chunks
    API->>G: LLM Prompt + Context
    G-->>API: Translation Result
    API-->>FE: Return Result
```

## 3. Database Schema (ERD)

Updated schema including Multi-tenant Knowledge Base models.

```mermaid
erDiagram
    users ||--o{ api_keys : has
    users ||--o{ translations : creates
    users ||--o{ jobs : triggers
    users ||--o{ vector_collections : owns

    users {
        string id PK
        string email
        string name
        timestamp created_at
    }

    api_keys {
        int id PK
        string provider "gemini|openai"
        string encrypted_key
        boolean is_active
    }

    vector_collections {
        uuid id PK
        string name
        string scope "private|global"
        string chroma_collection_name
        boolean is_enabled
    }

    vector_collections ||--o{ collection_documents : contains

    collection_documents {
        uuid id PK
        string filename
        string file_type
        string status "pending|processing|complete"
        int chunk_count
        jsonb chunk_ids
    }

    translations {
        int id PK
        string ocr_text
        string rag_context
        string llm_response
        string correction_model
        string rag_model
    }

    jobs {
        uuid id PK
        string status
        jsonb result_json
    }
```

## 4. Container Deployment View

Physical deployment structure.

```mermaid
graph TD
    subgraph Host Machine
        subgraph Docker Compose
            fe[Frontend Container]
            be[Backend API Container]
            worker[Celery Worker Container]
            redis[Redis :6379]
            db[Postgres :5432]
            
            fe -->|:8001/api| be
            be -->|postgres://| db
            be -->|redis://| redis
            
            worker -->|redis://| redis
            worker -->|postgres://| db
            worker -.->|File System| chromadata[(Chroma Persistence)]
            be -.->|File System| chromadata
        end
    end
    
    be -->|HTTPS| gemini[Google Gemini API]
    worker -->|HTTPS| gemini
```

## 5. State Diagrams

### Document Processing Lifecycle

```mermaid
stateDiagram-v2
    [*] --> Pending : User Upload
    Pending --> Processing : Worker Pick Up
    Processing --> Complete : Success
    Processing --> Failed : Error
    
    state Processing {
        ExtractText --> ChunkText
        ChunkText --> EmbedChunks
        EmbedChunks --> StoreInChroma
    }
```

## 6. System Health Check & Risks

During the architecture review, the following potential issue was identified regarding deployment:

### 🔴 Critical: ChromaDB Persistence in Docker

**Issue**: The current architecture relies on `chromadb.PersistentClient(path="./data/chroma_db")`.
- The **API Service** reads from this path to perform RAG retrieval.
- The **Celery Worker** writes to this path when embedding documents.

**Risk**: In a Docker Compose environment, `api` and `worker` are separate containers with isolated filesystems.
- If the Worker writes vectors, they are saved inside the Worker container.
- The API will check its own container, find an empty database, and return no results.

**Mitigation Required**:
You must ensure both services mount the **same host volume** to share the data directory.

```yaml
# docker-compose.yml example fix
services:
  backend:
    volumes:
      - ./data:/app/data  # <--- Shared Volume
  worker:
    volumes:
      - ./data:/app/data  # <--- Same Shared Volume
```
