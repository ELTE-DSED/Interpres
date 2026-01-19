# Project Plan: Scholarly Knowledge Base (RAG Management)

> **Task 10** from `PLAN-scaling-queue-arch.md`
> **Decision**: Option C (Hybrid) with multiple user collections, no sharing, global toggle

---

## 0. Context & Requirements

### Goal
Allow users to manage their own context libraries (Vector DB) for enhanced manuscript translation.

### User Decisions
| Question | Answer |
|----------|--------|
| Multiple collections per user? | ✅ Yes |
| Cross-user sharing? | ❌ No (design for future) |
| Disable global collections? | ✅ Yes |

### Current State
- ChromaDB with hardcoded `latin_texts`, `latin_dictionary` collections
- No user-collection linking in database
- Empty library page folder exists
- Celery infrastructure already in place

---

## Phase 10.1: Database Schema

**Goal:** Add models to track user collections and documents.

### Task 10.1.1: VectorCollection Model

#### [NEW] migrations/add_vector_collections.py

Create Alembic migration (or manual SQL) for:

```sql
CREATE TABLE vector_collections (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id TEXT REFERENCES users(id) ON DELETE CASCADE,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    scope VARCHAR(50) DEFAULT 'private',  -- 'global', 'private' (future: 'shared')
    chroma_collection_name VARCHAR(255) UNIQUE NOT NULL,
    is_enabled BOOLEAN DEFAULT TRUE,  -- user can disable collections
    document_count INTEGER DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- Index for fast user lookups
CREATE INDEX idx_vector_collections_user_id ON vector_collections(user_id);
```

#### [MODIFY] db/models.py

Add SQLAlchemy model:

```python
class VectorCollection(Base):
    __tablename__ = "vector_collections"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    scope: Mapped[str] = mapped_column(String(50), default="private")  # 'global', 'private'
    chroma_collection_name: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    document_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(TIMESTAMP, server_default=func.now(), onupdate=func.now())

    user: Mapped[Optional["User"]] = relationship(back_populates="collections")
    documents: Mapped[List["CollectionDocument"]] = relationship(back_populates="collection", cascade="all, delete-orphan")
```

> **USER ACTION**: Commit "feat(db): add VectorCollection model for user knowledge bases"

---

### Task 10.1.2: CollectionDocument Model

#### [MODIFY] db/models.py

```python
class CollectionDocument(Base):
    __tablename__ = "collection_documents"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    collection_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vector_collections.id", ondelete="CASCADE"), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(50))  # 'pdf', 'txt', 'md'
    file_size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    chunk_ids: Mapped[Optional[List[str]]] = mapped_column(JSONB, default=list)  # ChromaDB IDs for deletion
    status: Mapped[str] = mapped_column(String(50), default="pending")  # 'pending', 'processing', 'complete', 'failed'
    error_message: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(TIMESTAMP, server_default=func.now())

    collection: Mapped["VectorCollection"] = relationship(back_populates="documents")
```

#### [MODIFY] db/models.py - User model

Add relationship to User:

```python
class User(Base):
    # ... existing fields ...
    collections: Mapped[List["VectorCollection"]] = relationship(back_populates="user", cascade="all, delete-orphan")
```

> **USER ACTION**: Commit "feat(db): add CollectionDocument model for tracking uploaded files"

---

### Task 10.1.3: Seed Global Collections

#### [NEW] scripts/seed_global_collections.py

Create script to register existing global collections in database:

```python
GLOBAL_COLLECTIONS = [
    {
        "name": "Latin Texts",
        "description": "Classical and medieval Latin text corpus",
        "chroma_collection_name": "latin_texts",
        "scope": "global"
    },
    {
        "name": "Latin Dictionary",
        "description": "Latin vocabulary and definitions",
        "chroma_collection_name": "latin_dictionary",
        "scope": "global"
    }
]
```

> **USER ACTION**: Commit "feat(db): seed global vector collections in database"

---

## Phase 10.2: Backend API

**Goal:** Expose collection and document management via REST API.

### Task 10.2.1: Collections CRUD Endpoints

#### [NEW] routes/collections.py

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/collections` | List user's collections + enabled globals |
| `POST` | `/api/collections` | Create new collection |
| `GET` | `/api/collections/{id}` | Get collection details |
| `PATCH` | `/api/collections/{id}` | Update collection (name, description, is_enabled) |
| `DELETE` | `/api/collections/{id}` | Delete collection (cascade to ChromaDB) |

**Request/Response Schemas:**

```python
class CollectionCreate(BaseModel):
    name: str
    description: Optional[str] = None

class CollectionUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    is_enabled: Optional[bool] = None

class CollectionResponse(BaseModel):
    id: UUID
    name: str
    description: Optional[str]
    scope: str  # 'global' or 'private'
    is_enabled: bool
    document_count: int
    created_at: datetime
```

> **USER ACTION**: Commit "feat(api): add collection CRUD endpoints"

---

### Task 10.2.2: Document Upload Endpoint

#### [MODIFY] routes/collections.py

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/collections/{id}/documents` | Upload document(s) to collection |
| `GET` | `/api/collections/{id}/documents` | List documents in collection |
| `DELETE` | `/api/collections/{id}/documents/{doc_id}` | Delete document + ChromaDB chunks |

**Upload Flow:**
1. Validate file type (`.pdf`, `.txt`, `.md`)
2. Create `CollectionDocument` record with `status='pending'`
3. Save file to temporary storage
4. Trigger Celery task `embed_document_task.delay(document_id)`
5. Return document ID immediately

> **USER ACTION**: Commit "feat(api): add document upload and management endpoints"

---

### Task 10.2.3: Collection Search/Query Endpoint

#### [MODIFY] routes/collections.py

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/collections/search` | Search across enabled collections |

**Request:**
```python
class CollectionSearchRequest(BaseModel):
    query: str
    collection_ids: Optional[List[UUID]] = None  # If None, search all enabled
    limit: int = 5
```

**Response:**
```python
class SearchResult(BaseModel):
    content: str
    source: str
    collection_name: str
    distance: float
```

> **USER ACTION**: Commit "feat(api): add collection search endpoint"

---

## Phase 10.3: RAG Service Refactoring

**Goal:** Update RAG service to support dynamic collection selection.

### Task 10.3.1: Refactor ChromaDBRAGService

#### [MODIFY] services/rag_services.py

**Key Changes:**

```python
class ChromaDBRAGService(RAGInterface):
    def __init__(self, persistence_path: str = "./data/chroma_db", api_keys: Dict[str, str] = None):
        self.client = chromadb.PersistentClient(path=persistence_path)
        gemini_key = api_keys.get("gemini") if api_keys else None
        self.embedding_service = get_embedding_service(api_key=gemini_key)

    async def retrieve_context(
        self, 
        query: str, 
        collection_names: List[str] = None,  # NEW: Dynamic collection selection
        limit_per_collection: int = 3
    ) -> List[str]:
        """
        Retrieve relevant context from specified collections.
        
        Args:
            query: Search query
            collection_names: List of ChromaDB collection names to search
            limit_per_collection: Max results per collection
        """
        if not collection_names:
            collection_names = []  # Empty = no context
        
        # ... existing query logic, but iterate over collection_names param ...
```

**Factory Update:**

```python
def get_user_collection_names(user_id: str, db_session) -> List[str]:
    """Get ChromaDB collection names for user's enabled collections."""
    from db import get_enabled_collections_for_user
    collections = get_enabled_collections_for_user(user_id, db_session)
    return [c.chroma_collection_name for c in collections]
```

> **USER ACTION**: Commit "refactor(rag): support dynamic collection selection in RAG service"

---

### Task 10.3.2: Update Pipeline to Use Collection Selection

#### [MODIFY] pipeline.py

Update `run_pipeline` and `run_batch_pipeline` to:
1. Accept `collection_ids` parameter (from frontend)
2. Resolve to ChromaDB collection names
3. Pass to RAG service

```python
async def run_pipeline(
    # ... existing params ...
    collection_ids: Optional[List[str]] = None,  # NEW
) -> PipelineResult:
    # Resolve collection names from IDs
    collection_names = []
    if collection_ids:
        collection_names = resolve_collection_names(collection_ids, user_id)
    
    # Pass to RAG
    rag_context = await rag_service.retrieve_context(
        query=ocr_text,
        collection_names=collection_names
    )
```

> **USER ACTION**: Commit "feat(pipeline): integrate collection selection into translation pipeline"

---

## Phase 10.4: Document Processing Tasks

**Goal:** Implement Celery tasks for document chunking and embedding.

### Task 10.4.1: Document Embed Task

#### [MODIFY] tasks.py

```python
@celery_app.task(bind=True)
def embed_document_task(self, document_id: str):
    """
    Process a document: chunk → embed → store in ChromaDB.
    
    Steps:
    1. Load document from temp storage
    2. Extract text (PDF: pdf2image + OCR, TXT/MD: direct read)
    3. Chunk text (e.g., 500 chars with 100 overlap)
    4. Generate embeddings via Gemini
    5. Store in ChromaDB with metadata
    6. Update CollectionDocument status and chunk_ids
    """
    from db import get_document, update_document_status
    from services.embeddings import get_embedding_service
    
    try:
        doc = get_document(document_id)
        update_document_status(document_id, "processing")
        
        # 1. Extract text
        text = extract_text(doc.file_path, doc.file_type)
        
        # 2. Chunk
        chunks = chunk_text(text, chunk_size=500, overlap=100)
        
        # 3. Embed
        embedding_service = get_embedding_service(api_key=get_user_gemini_key(doc.collection.user_id))
        embeddings = embedding_service.embed_documents([c["text"] for c in chunks])
        
        # 4. Store in ChromaDB
        collection = get_or_create_chroma_collection(doc.collection.chroma_collection_name)
        chunk_ids = [f"{document_id}_{i}" for i in range(len(chunks))]
        collection.add(
            ids=chunk_ids,
            embeddings=embeddings,
            documents=[c["text"] for c in chunks],
            metadatas=[{"source": doc.filename, "chunk_index": i} for i in range(len(chunks))]
        )
        
        # 5. Update status
        update_document_status(document_id, "complete", chunk_ids=chunk_ids, chunk_count=len(chunks))
        
    except Exception as e:
        update_document_status(document_id, "failed", error_message=str(e))
        raise
```

> **USER ACTION**: Commit "feat(tasks): add document embedding celery task"

---

### Task 10.4.2: Document Deletion Handler

#### [NEW] db/collections.py

```python
def delete_document_with_chunks(document_id: str, chroma_client):
    """Delete document record and its ChromaDB chunks."""
    doc = get_document(document_id)
    
    if doc.chunk_ids:
        collection = chroma_client.get_collection(doc.collection.chroma_collection_name)
        collection.delete(ids=doc.chunk_ids)
    
    # PostgreSQL cascade will handle the record
    delete_document_record(document_id)
```

> **USER ACTION**: Commit "feat(db): add document deletion with ChromaDB cleanup"

---

## Phase 10.5: Frontend UI

**Goal:** Create Library page for document management.

### Task 10.5.1: Library Page Structure

#### [NEW] frontend/app/library/page.tsx

**Layout:**
```
┌─────────────────────────────────────────────────────────┐
│  📚 Knowledge Library                    [+ New Collection] │
├─────────────────────────────────────────────────────────┤
│  ┌─────────────────┐  ┌─────────────────┐              │
│  │ 🌍 Latin Texts  │  │ 🌍 Dictionary   │   (Global)   │
│  │ ☑ Enabled       │  │ ☑ Enabled       │              │
│  │ 142 chunks      │  │ 5,230 chunks    │              │
│  └─────────────────┘  └─────────────────┘              │
├─────────────────────────────────────────────────────────┤
│  My Collections                                         │
│  ┌─────────────────┐  ┌─────────────────┐              │
│  │ 📁 Vatican Mss  │  │ 📁 Thesis Refs  │              │
│  │ ☑ Enabled       │  │ ☐ Disabled      │              │
│  │ 3 documents     │  │ 7 documents     │              │
│  │ [Open] [Delete] │  │ [Open] [Delete] │              │
│  └─────────────────┘  └─────────────────┘              │
└─────────────────────────────────────────────────────────┘
```

> **USER ACTION**: Commit "feat(ui): add library page with collection grid"

---

### Task 10.5.2: Collection Detail Modal/Page

#### [NEW] frontend/app/library/[id]/page.tsx

**Features:**
- Collection name/description (editable)
- Document list with status indicators
- Upload zone (drag & drop)
- Delete documents
- Enable/disable toggle

> **USER ACTION**: Commit "feat(ui): add collection detail page with document management"

---

### Task 10.5.3: Update Sidebar

#### [MODIFY] frontend/components/Sidebar.tsx

Add "Library" navigation item:

```tsx
const LibraryIcon = () => (
    <svg className="w-5 h-5" fill="none" stroke="currentColor" viewBox="0 0 24 24">
        <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} 
              d="M8 14v3m4-3v3m4-3v3M3 21h18M3 10h18M3 7l9-4 9 4M4 10h16v11H4V10z" />
    </svg>
);

const navItems: NavItem[] = [
    { href: "/scriptorium", label: "Scriptorium", icon: <HomeIcon /> },
    { href: "/library", label: "Library", icon: <LibraryIcon /> },  // NEW
    { href: "/history", label: "Archives", icon: <HistoryIcon /> },
    // ...
];
```

> **USER ACTION**: Commit "feat(ui): add Library link to sidebar navigation"

---

### Task 10.5.4: Collection Selector in Main Page

#### [MODIFY] frontend/components/FormControls.tsx

Add collection multi-select to pipeline form:

```tsx
<CollectionSelector
    collections={userCollections}
    selectedIds={selectedCollectionIds}
    onSelectionChange={setSelectedCollectionIds}
/>
```

> **USER ACTION**: Commit "feat(ui): add collection selector to translation form"

---

## ✅ Verification Checklist

### Database
- [ ] Run migration: `VectorCollection` and `CollectionDocument` tables exist
- [ ] Global collections seeded in database
- [ ] User foreign key cascade works (delete user → delete collections)

### API
- [ ] `GET /api/collections` returns global + user collections
- [ ] `POST /api/collections` creates new collection with unique ChromaDB name
- [ ] `POST /api/collections/{id}/documents` triggers Celery task
- [ ] `DELETE /api/collections/{id}` removes ChromaDB collection

### Document Processing
- [ ] Upload PDF → chunks appear in ChromaDB
- [ ] Upload TXT → chunks appear in ChromaDB
- [ ] Delete document → chunks removed from ChromaDB

### RAG Integration
- [ ] Translation with selected collections retrieves relevant context
- [ ] Disabled collections are excluded from search
- [ ] Empty collection selection → no RAG context

### UI
- [ ] Library page displays all collections
- [ ] Collection detail page allows document management
- [ ] Sidebar shows Library link
- [ ] Main page has collection selector

---

## File Summary

| Action | File |
|--------|------|
| NEW | `db/migrations/add_vector_collections.py` |
| MODIFY | `db/models.py` |
| NEW | `scripts/seed_global_collections.py` |
| NEW | `routes/collections.py` |
| MODIFY | `services/rag_services.py` |
| MODIFY | `pipeline.py` |
| MODIFY | `tasks.py` |
| NEW | `db/collections.py` |
| NEW | `frontend/app/library/page.tsx` |
| NEW | `frontend/app/library/[id]/page.tsx` |
| MODIFY | `frontend/components/Sidebar.tsx` |
| MODIFY | `frontend/components/FormControls.tsx` |
