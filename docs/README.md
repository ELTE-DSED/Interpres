# Interpres UML Diagrams

This directory contains PlantUML diagram definitions for the Interpres medieval manuscript transcription system.

## Diagram Files

### 1. Class Diagram

**File**: `class_diagram.puml`

Shows the complete object-oriented architecture:

- 4 core interfaces (OCR, Correction, RAG, LLM)
- Pipeline orchestrator with Strategy Pattern
- 13 service implementations
- Database models (User, APIKey, Translation, Prompt)
- Model configuration classes

Generate: `plantuml class_diagram.puml`

---

### 2. Use Case Diagram

**File**: `use_case_diagram.puml`

Illustrates user interactions:

- 3 actor types (User, Guest, Authenticated)
- 26 use cases across 6 categories
- Include/extend relationships
- Access control boundaries

Generate: `plantuml use_case_diagram.puml`

---

### 3. Pipeline State Diagram

**File**: `pipeline_state_diagram.puml`

Main processing flow states:

- Image upload and configuration
- Processing pipeline stages (OCR → Correction → RAG → LLM)
- Streaming states for real-time updates
- Error handling paths
- History viewing states

Generate: `plantuml pipeline_state_diagram.puml`

---

### 4. Authentication State Diagram

**File**: `auth_state_diagram.puml`

OAuth authentication flow states:

- Guest mode vs authenticated mode
- Google OAuth redirect flow
- JWT token generation and lifecycle
- Feature access based on auth state

Generate: `plantuml auth_state_diagram.puml`

---

### 5. Image Processing Sequence

**File**: `image_processing_sequence.puml`

End-to-end processing workflow:

- User interaction with frontend
- API request/response flow
- Sequential pipeline stages
- Server-Sent Events (SSE) streaming
- Conditional database save

Generate: `plantuml image_processing_sequence.puml`

---

### 6. Authentication Sequence

**File**: `auth_sequence.puml`

OAuth2 login flow:

- Google OAuth consent
- Token exchange
- User record creation
- JWT generation and storage
- Protected route access

Generate: `plantuml auth_sequence.puml`

---

### 7. Component Diagram

**File**: `component_diagram.puml`

System architecture layers:

- Frontend (Next.js)
- API Layer (FastAPI)
- Business Logic (Pipeline + Services)
- Data Layer (SQLite, Files, Encryption)
- External APIs (Google, Gemini, OpenAI)
- ML Models (TrOCR, Qwen, PaddleOCR, ByT5, ChromaDB)

Generate: `plantuml component_diagram.puml`

---

### 8. Database Schema

**File**: `database_schema.puml`

Entity-Relationship Diagram:

- 4 tables (users, api_keys, translations, prompts)
- Foreign key relationships
- Primary/unique constraints
- Field descriptions

Generate: `plantuml database_schema.puml`

---

## Generating Diagrams

### Prerequisites

Install PlantUML:

```bash
# macOS
brew install plantuml

# Or install Java and download plantuml.jar
java -jar plantuml.jar diagram.puml
```

### Generate All Diagrams

```bash
cd docs
plantuml *.puml
```

This will create PNG images for all diagrams.

### Generate as SVG (Scalable)

```bash
plantuml -tsvg *.puml
```

### Generate as PDF

```bash
plantuml -tpdf *.puml
```

### Online Viewer

Alternatively, use the online PlantUML server:

- Copy `.puml` content
- Paste at: http://www.plantuml.com/plantuml/uml/

---

## Diagram Summary

| Diagram             | Type        | Classes/Elements | File                           |
| ------------------- | ----------- | ---------------- | ------------------------------ |
| Class Diagram       | Structure   | 25+ classes      | class_diagram.puml             |
| Use Case            | Behavior    | 26 use cases     | use_case_diagram.puml          |
| Pipeline State      | Behavior    | 15+ states       | pipeline_state_diagram.puml    |
| Auth State          | Behavior    | 7 states         | auth_state_diagram.puml        |
| Processing Sequence | Interaction | 8 participants   | image_processing_sequence.puml |
| Auth Sequence       | Interaction | 4 participants   | auth_sequence.puml             |
| Component           | Structure   | 6 layers         | component_diagram.puml         |
| Database Schema     | Structure   | 4 entities       | database_schema.puml           |

---

## Key Design Patterns

### Strategy Pattern

The Pipeline class uses interfaces (OCRInterface, LLMInterface, etc.) allowing runtime swapping of implementations.

### Factory Pattern

`from_model_ids()` creates pipelines with specific service implementations based on model IDs.

### Lazy Loading

ML models are loaded only when first used via `_load_model()` methods.

### Repository Pattern

Database operations abstracted into modules (users.py, translations.py, etc.).

---

## Architecture Highlights

- **Modular Design**: 13 service implementations across 4 interfaces
- **Streaming Support**: Real-time updates via Server-Sent Events
- **Security**: JWT authentication, encrypted API keys (Fernet)
- **Persistence**: SQLite with translations, prompts, and user data
- **Multi-Model**: 6 OCR + 4 LLM + 2 RAG + 2 Correction = 14 models
- **API Integration**: Google OAuth, Gemini API, OpenAI API

---

## For BSc Thesis

These diagrams provide comprehensive visual documentation suitable for:

- System design chapters
- Architecture documentation
- User interaction flows
- Database design specification
- Implementation details

All diagrams follow UML 2.x standards and are generated using PlantUML for professional presentation quality.
