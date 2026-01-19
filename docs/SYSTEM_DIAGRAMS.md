# System Diagrams

This document serves as the index for the project's architectural diagrams. All source files are located in `docs/diagrams/` in PlantUML format (`.puml`).

## 1. System Context (C4 Level 1)
High-level view of Interpres and its external dependencies (LLM Provider only., Modal, Users).
![Context](./diagrams/c4_context.puml)

## 2. Container/Component View (C4 Level 2)
Detailed view of the application containers and internal components.
![Components](./diagrams/component_diagram.puml)

## 3. Deployment View
Physical deployment architecture including Docker containers and Modal.com remote services.
![Deployment](./diagrams/deployment.puml)

## 4. Class Diagram
Core classes, interfaces, and their relationships, including the new Modal service wrappers.
![Classes](./diagrams/class_diagram.puml)

## 5. Streaming Pipeline (Sequence)
The main execution flow for processing images with real-time feedback (OCR -> RAG -> LLM).
![Streaming](./diagrams/streaming_pipeline.puml)

## 6. Auth Sequence
User authentication flow via Google OAuth and JWT.
![Auth](./diagrams/auth_sequence.puml)

## 7. Database ERD
Entity Relationship Diagram for PostgreSQL metadata and Modal Vector Volumes.
![ERD](./diagrams/database_erd.puml)

## 8. Ingestion Sequence (Knowledge Base)
Flow for uploading and embedding documents into the RAG system.
![Ingestion](./diagrams/ingestion_sequence.puml)

## 9. Pipeline State (Lifecycle)
State machine for the pipeline execution lifecycle (Idle -> Processing -> Streaming -> Complete).
![Pipeline State](./diagrams/pipeline_state.puml)

## 10. Auth State
User authentication state transitions (Guest -> Authenticating -> Authenticated).
![Auth State](./diagrams/auth_state.puml)

## 11. RAG Pipeline (Knowledge Base)
Detailed sequence for document ingestion and context retrieval using Modal.
![RAG](./diagrams/rag_pipeline.puml)

## 12. Use Case Diagram
High-level user capabilities and system features.
![Use Case](./diagrams/use_case.puml)

---
*Note: Render these diagrams using a PlantUML viewer or extension.*
