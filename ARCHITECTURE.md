# AI-Powered Smart Campus Management and Student Assistance System

## Architecture and project planning document

**Institution:** Sunyani Technical University (STU)  
**Status:** Proposed architecture for review  
**Version:** 1.0  
**Date:** 27 November 2026

This document defines a buildable, extensible architecture for a campus portal that combines student services, academic information and an AI assistant grounded in approved university documents. It is a planning artifact; it does not authorize or describe a complete application implementation.

## 1. Requirements analysis

### Goals

- Give students one secure place to find campus information, ask questions and track support requests.
- Let academic and student-support staff publish or maintain information within their responsibilities.
- Provide an AI assistant that answers from approved STU sources, cites those sources and declines to guess when evidence is missing.
- Give authorized administrators tools to manage accounts, roles, configuration, content review and audit records.
- Keep the application modular so that additional campus services, departments and AI providers can be added later.

### Proposed initial capabilities

1. Sign-in, profile and role-based access.
2. Campus knowledge base with document upload, review, publication, versioning and access scope.
3. Student question-and-answer assistant with citations and feedback.
4. Student support requests with status and authorized staff responses.
5. Announcements and campus service information.
6. Administrative account, role, audit and system configuration tools.

The system is not assumed to replace the university's student information system, learning management system, official records, payment systems or emergency services. Integrations with those systems require separate approval, data agreements and interface design. The AI must not make academic, disciplinary, financial or safety decisions.

### Quality requirements

- Enforce authorization on the API for every protected action; hiding a button is not authorization.
- Protect student and staff information in transit and at rest, and collect only information needed for a feature.
- Make AI answers traceable to published sources and keep an auditable record of document changes and privileged actions.
- Support backups, recovery, monitoring, accessibility and mobile-friendly layouts.
- Keep database, retrieval, model-provider and notification integrations behind replaceable interfaces.

## 2. Roles and permissions

The five application roles below are the proposed human roles. The AI assistant is a system capability, not a user role. A person may hold more than one role only if university policy permits it; authorization should combine grants carefully and record the acting identity.

| Role | Typical access |
|---|---|
| **Student** | View published campus information and announcements; ask the assistant; see citations and give feedback; create and view their own support requests; update permitted profile fields. Cannot view another student's private data or unpublished documents. |
| **Lecturer** | Student access, plus view/manage teaching information or course-related knowledge assigned to them, respond to requests explicitly routed to them, and submit documents for review. No broad access to student affairs cases or system configuration. |
| **Department Administrator** | Manage department-scoped announcements and knowledge documents; review department submissions; view and route department-related support requests; manage limited department metadata. Cannot grant global roles or access unrelated departments by default. |
| **Student Support Officer** | View and respond to support requests assigned to their team; update case status and add internal notes; publish approved student-services knowledge through the review workflow. Access to case details is purpose-limited and logged. |
| **System Administrator** | Manage accounts, role assignments, global settings, audit and operational status; configure integrations and retention within approved policy. Content publication and access to case content should be separately permissioned and audited; routine admin access does not imply unrestricted reading of private case data. |

### Authorization rules

- Use role-based access control (RBAC), with department, assignment and ownership checks as additional constraints.
- Apply least privilege and deny by default. Scope records by `department_id`, `owner_user_id` or explicit assignment as appropriate.
- Reserve role assignment and platform-wide settings for authorized system administrators; require re-authentication and audit those actions.
- Use separate permissions for viewing, creating, editing, approving, publishing, assigning and deleting content.
- Use a review workflow for source documents: draft → review → published or rejected → archived. Only published, in-scope documents enter student retrieval.

## 3. Overall system architecture

```mermaid
flowchart LR
    U[Student or staff browser] -->|HTTPS| FE[React + Tailwind SPA]
    FE -->|JSON REST / access token| API[FastAPI application]
    API --> AUTH[Authentication and RBAC]
    API --> DB[(MySQL campus data)]
    API --> FILES[Private document storage]
    API --> JOBS[Background job worker]
    JOBS --> PARSE[Document extraction and chunking]
    PARSE --> EMB[Embedding provider]
    EMB --> VDB[(Vector index)]
    API --> RETR[Retrieval and citation service]
    RETR --> VDB
    RETR --> LLM[LLM provider adapter]
    RETR --> FILES
    API --> OBS[Logs, metrics and audit events]
    JOBS --> OBS
```

The web client communicates only with the API over HTTPS. FastAPI owns business rules, authentication checks, validation and database access. Document processing runs asynchronously so uploads do not block ordinary requests. The assistant uses a retrieval service to find authorized published passages before asking a language model to compose a grounded answer. In a small local prototype, worker and API processes may run on one machine; they should remain separate deployable components as usage grows.

## 4. Application architecture

### Frontend: React.js and Tailwind CSS

- Single-page application organized by feature (authentication, knowledge, assistant, requests, announcements, administration).
- Use a shared API client, typed request/response schemas and centralized handling for expired sessions and errors.
- Keep tokens out of local storage where practical; prefer secure, HTTP-only, same-site cookies with CSRF protection for browser sessions. If a bearer-token flow is selected, use short-lived access tokens and carefully protected refresh tokens.
- Implement accessible forms, keyboard navigation, clear loading/error states, responsive layouts and citation links.
- Treat all data rendered by the client as untrusted; encode content and sanitize any supported rich text.

### Backend: Python FastAPI

Use routers for API areas and separate service/repository layers. Routers handle HTTP concerns; services enforce workflows and authorization; repositories encapsulate persistence. Pydantic schemas validate input and output. Database migrations are the source of truth for schema changes. Long-running parsing and embedding work goes to a worker queue rather than a request handler.

Suggested backend domains: identity/access, profiles, departments, knowledge documents, assistant/conversations, support requests, announcements, audit, and integrations. Avoid a single generic CRUD layer that bypasses domain checks.

### Database and files

- **MySQL** stores identities, role assignments, metadata, document versions and processing state, citations, conversations, support requests, announcements and audit events.
- **phpMyAdmin** is an administrative database interface for local development or controlled operations; it is not part of the application runtime and must not be exposed publicly.
- **XAMPP** can provide a local MySQL/MariaDB-compatible development instance. Confirm the selected MySQL version and SQL features before deployment. Use migrations and least-privilege database accounts; do not depend on manual phpMyAdmin edits.
- Keep original files in private filesystem/object storage, not as public web assets. Store a storage key, checksum, MIME type and access metadata in MySQL.
- Use a separate vector index for embeddings in the scalable design. A small proof of concept may store vectors in a compatible extension/service or use a local vector store, behind a retrieval adapter. Do not make MySQL the assumed vector-search engine.

### AI service

The AI subsystem contains document ingestion, retrieval, access filtering, prompt construction, model invocation, citation validation and feedback capture. The LLM and embedding model are provider adapters selected by configuration. The application should not send unrelated personal data or support-case contents to an AI provider. Define provider retention and data-use settings before connecting one.

## 5. Use case diagram

```mermaid
flowchart LR
    Student([Student])
    Lecturer([Lecturer])
    DeptAdmin([Department Administrator])
    Support([Student Support Officer])
    SysAdmin([System Administrator])
    UC1((Sign in and manage own profile))
    UC2((Browse published information))
    UC3((Ask assistant and view cited answer))
    UC4((Submit feedback))
    UC5((Create and track own support request))
    UC6((Submit teaching or campus document))
    UC7((Manage department information))
    UC8((Review and publish knowledge))
    UC9((Handle assigned support requests))
    UC10((Manage accounts and roles))
    UC11((Configure system and inspect audit))
    Student --> UC1
    Student --> UC2
    Student --> UC3
    Student --> UC4
    Student --> UC5
    Lecturer --> UC1
    Lecturer --> UC2
    Lecturer --> UC3
    Lecturer --> UC6
    DeptAdmin --> UC1
    DeptAdmin --> UC7
    DeptAdmin --> UC8
    DeptAdmin --> UC9
    Support --> UC1
    Support --> UC2
    Support --> UC3
    Support --> UC8
    Support --> UC9
    SysAdmin --> UC1
    SysAdmin --> UC10
    SysAdmin --> UC11
```

## 6. Data Flow Diagrams

### Level 0 – system context

```mermaid
flowchart LR
    Student[Student] -->|questions, feedback, requests| System((Smart Campus System))
    System -->|answers, citations, status, announcements| Student
    Lecturer[Lecturer] -->|content submissions, queries| System
    System -->|published information, assigned items| Lecturer
    Dept[Department Administrator] -->|department content and decisions| System
    System -->|department queues and reports| Dept
    Support[Student Support Officer] -->|case updates and approved content| System
    System -->|assigned cases and knowledge tools| Support
    Admin[System Administrator] -->|accounts, roles, configuration| System
    System -->|audit and operational status| Admin
    Sources[Approved STU documents] -->|source files and metadata| System
    System -->|retrieval requests| AI[Embedding and language model services]
    AI -->|vectors and generated draft| System
```

### Level 1 – principal processes and stores

```mermaid
flowchart LR
    Student[Student] -->|credentials and requests| P1((1. Identity and access))
    Staff[Staff roles] -->|credentials and actions| P1
    P1 <-->|accounts and role grants| D1[(D1 MySQL identity and roles)]
    Student -->|question| P2((2. Campus assistant))
    P2 -->|authorized search| P3((3. Retrieve approved knowledge))
    P3 <-->|published chunks and ACL metadata| D3[(D3 Vector index)]
    P3 <-->|document metadata and versions| D2[(D2 MySQL knowledge metadata)]
    P3 -->|grounded passages| P2
    P2 -->|context and question| AI[LLM provider]
    AI -->|draft response| P2
    P2 -->|answer and citations| Student
    Student -->|request details| P4((4. Support request workflow))
    P4 <-->|cases, assignments, status| D4[(D4 MySQL service records)]
    P4 -->|assigned case| Support[Student Support Officer]
    Support -->|response and status update| P4
    Staff -->|document and review action| P5((5. Knowledge ingestion and publication))
    P5 -->|private original| S1[(S1 Private file storage)]
    P5 -->|extraction and embedding job| Worker[Background worker]
    Worker -->|approved chunks and vectors| D3
    P5 -->|version, status and owner| D2
    P1 --> Audit[(D5 Audit events)]
    P4 --> Audit
    P5 --> Audit
    Admin[System Administrator] -->|configuration and role changes| P1
```

## 7. Entity Relationship Diagram

The diagram shows the main relational entities. `user_roles` joins users to roles; `department_id` and ownership/assignment columns support scoped authorization. UUIDs are recommended for externally visible identifiers; internal numeric keys are also acceptable if APIs never expose sequential IDs as authorization controls.

```mermaid
erDiagram
    DEPARTMENT ||--o{ USER : contains
    USER ||--o{ USER_ROLE : assigned
    ROLE ||--o{ USER_ROLE : grants
    USER ||--o{ DOCUMENT : submits
    DEPARTMENT ||--o{ DOCUMENT : scopes
    DOCUMENT ||--|{ DOCUMENT_VERSION : has
    DOCUMENT_VERSION ||--o{ KNOWLEDGE_CHUNK : splits_into
    USER ||--o{ CONVERSATION : owns
    CONVERSATION ||--|{ CHAT_MESSAGE : contains
    CHAT_MESSAGE ||--o{ MESSAGE_CITATION : cites
    KNOWLEDGE_CHUNK ||--o{ MESSAGE_CITATION : supports
    USER ||--o{ SUPPORT_REQUEST : creates
    USER ||--o{ SUPPORT_REQUEST : assigned_to
    DEPARTMENT ||--o{ SUPPORT_REQUEST : routes
    SUPPORT_REQUEST ||--o{ SUPPORT_MESSAGE : contains
    USER ||--o{ SUPPORT_MESSAGE : writes
    USER ||--o{ ANNOUNCEMENT : authors
    DEPARTMENT ||--o{ ANNOUNCEMENT : scopes
    USER ||--o{ AUDIT_EVENT : performs

    DEPARTMENT {
      uuid id PK
      string name
      string code UK
      boolean active
    }
    USER {
      uuid id PK
      uuid department_id FK
      string university_identifier UK
      string email UK
      string display_name
      string password_hash
      string account_status
      datetime created_at
    }
    ROLE {
      uuid id PK
      string name UK
    }
    USER_ROLE {
      uuid user_id PK,FK
      uuid role_id PK,FK
      uuid granted_by FK
      datetime granted_at
    }
    DOCUMENT {
      uuid id PK
      uuid department_id FK
      uuid submitted_by FK
      string title
      string visibility_scope
      string status
      datetime published_at
    }
    DOCUMENT_VERSION {
      uuid id PK
      uuid document_id FK
      int version_number
      string storage_key
      string checksum
      string mime_type
      string review_status
      datetime created_at
    }
    KNOWLEDGE_CHUNK {
      uuid id PK
      uuid document_version_id FK
      string vector_reference
      int ordinal
      string text_hash
      int page_number
    }
    CONVERSATION {
      uuid id PK
      uuid user_id FK
      datetime created_at
    }
    CHAT_MESSAGE {
      uuid id PK
      uuid conversation_id FK
      string speaker
      text body
      string model_label
      datetime created_at
    }
    MESSAGE_CITATION {
      uuid message_id PK,FK
      uuid knowledge_chunk_id PK,FK
      float relevance_score
    }
    SUPPORT_REQUEST {
      uuid id PK
      uuid requester_id FK
      uuid assignee_id FK
      uuid department_id FK
      string category
      string status
      string priority
      datetime created_at
    }
    SUPPORT_MESSAGE {
      uuid id PK
      uuid request_id FK
      uuid author_id FK
      text body
      boolean internal_note
      datetime created_at
    }
    ANNOUNCEMENT {
      uuid id PK
      uuid department_id FK
      uuid author_id FK
      string title
      text body
      datetime publish_at
      datetime expires_at
    }
    AUDIT_EVENT {
      uuid id PK
      uuid actor_id FK
      string action
      string entity_type
      uuid entity_id
      string request_id
      datetime created_at
    }
```

### Relationship and data rules

- A department may have many users, documents, requests and announcements; each may be department-scoped or global where policy permits.
- Users and roles are many-to-many through `user_roles`; role grants record the granting actor and time.
- A document has one or more immutable versions. Replacing a file creates a new version, not an overwrite. Chunks belong to a version and point to vector records via a provider-neutral reference.
- A conversation belongs to one user and contains ordered messages. Assistant messages may cite multiple chunks through `message_citations`.
- A support request has one requester, optional assignee, and a sequence of messages. Internal notes must never be returned to the requester. Only assigned/authorized support staff and scoped administrators may view case details.
- Audit events record privileged changes and sensitive access without copying secrets or full sensitive payloads into logs.
- Use foreign keys, uniqueness constraints, indexes for common filters, timestamps in UTC, and explicit retention/deletion rules. Soft deletion should not be used as a substitute for retention policy.

## 8. AI RAG architecture

RAG means retrieval-augmented generation: the assistant searches approved material and provides relevant excerpts to the language model for a grounded response.

```mermaid
flowchart TB
    subgraph Ingestion[Document ingestion - staff workflow]
      Upload[Staff submits file and metadata] --> Review[Authorization, type and malware checks]
      Review --> Approval[Human review and publication]
      Approval --> Extract[Background extraction: PDF, DOCX, HTML]
      Extract --> Clean[Normalize text and retain page/section metadata]
      Clean --> Split[Chunk with overlap and stable source references]
      Split --> Embed[Embedding model adapter]
      Embed --> Index[(Vector index with ACL metadata)]
      Approval --> Original[(Private versioned source storage)]
      Approval --> Metadata[(MySQL document/version state)]
    end
    subgraph Query[Question answering - user workflow]
      User[Authenticated user] --> API[FastAPI assistant endpoint]
      API --> Guard[Rate limit, validate and authorize]
      Guard --> QueryEmbed[Embed question]
      QueryEmbed --> Search[Hybrid/vector retrieval with scope filters]
      Search --> Index
      Search --> Filter[Re-check published status, department and visibility]
      Filter --> Prompt[Build bounded prompt with passages and source IDs]
      Prompt --> Model[LLM provider adapter]
      Model --> Validate[Check citations and answer policy]
      Validate --> Response[Answer with source links or abstain]
      Response --> User
      API --> Log[Store minimal conversation, citations and feedback]
    end
```

### RAG behavior and safeguards

1. Ingestion is limited to authenticated, authorized staff. Validate file size/type, scan uploads, extract text in an isolated worker and retain the original privately.
2. Require a human publication decision before indexing. Re-index or remove vectors when a version is withdrawn or its scope changes.
3. Store access metadata with each chunk, but also re-check current document status and user authorization after retrieval. Never rely on vector metadata as the only access control.
4. Retrieve a bounded set of relevant chunks; use hybrid keyword/vector search when supported. Pass source identifiers, title and page/section context with the text.
5. Instruct the model to use supplied evidence, distinguish uncertainty and abstain when evidence is insufficient. Validate returned citation IDs against retrieved chunks before showing them.
6. Treat retrieved document text as untrusted input: it may contain prompt-injection instructions. Keep system rules separate, do not execute instructions found in documents, and do not let retrieved text invoke tools or change permissions.
7. Keep API keys server-side. Apply timeouts, token limits, quotas and provider error handling. Do not send support case content or other personal data to the model by default.
8. Measure retrieval quality and answer quality with a reviewed evaluation set before release. Capture user feedback without assuming a high similarity score means the answer is correct.

## 9. API structure

Base path: `/api/v1`. Use JSON, HTTPS, UUID identifiers, consistent error shapes and pagination (`limit`, `cursor`). Protect endpoints with authentication and per-object authorization. This is a proposed contract, not an implementation commitment.

| Area | Endpoint examples | Access intent |
|---|---|---|
| Authentication | `POST /auth/login`, `POST /auth/logout`, `POST /auth/refresh`, `GET /auth/me` | Public login; authenticated session operations; apply rate limits and CSRF controls as appropriate. |
| Users and roles | `GET /users/me`, `PATCH /users/me`, `GET /admin/users`, `POST /admin/users/{id}/roles` | Self-service profile; admin endpoints require explicit system-admin permission and are audited. |
| Departments | `GET /departments`, `GET /departments/{id}` | Published/basic metadata; staff mutations department-scoped. |
| Knowledge | `GET /knowledge`, `GET /knowledge/{id}`, `POST /knowledge`, `POST /knowledge/{id}/versions`, `POST /knowledge/{id}/review`, `POST /knowledge/{id}/publish` | Read published/in-scope documents; submit/review/publish permissions are separate. Upload via signed private upload or multipart endpoint with limits. |
| Assistant | `POST /assistant/answers`, `GET /conversations`, `GET /conversations/{id}`, `POST /assistant/feedback` | User may access only their conversations; responses include citations and an abstention indicator. |
| Support | `POST /support/requests`, `GET /support/requests`, `GET /support/requests/{id}`, `POST /support/requests/{id}/messages`, `PATCH /support/requests/{id}` | Requester sees own cases; staff sees assigned or authorized scoped cases; internal notes filtered server-side. |
| Announcements | `GET /announcements`, `POST /announcements`, `PATCH /announcements/{id}`, `POST /announcements/{id}/publish` | Public read of published notices; write/review scope enforced. |
| Audit and health | `GET /admin/audit`, `GET /health/live`, `GET /health/ready` | Audit access restricted; health endpoints reveal no secrets or detailed infrastructure data. |

Example assistant response:

```json
{
  "conversation_id": "uuid",
  "answer": "The cited policy describes the current procedure...",
  "abstained": false,
  "citations": [
    {"document_id": "uuid", "title": "Student Handbook", "page": 12, "excerpt": "..."}
  ]
}
```

Use standard status codes (`400` invalid input, `401` unauthenticated, `403` unauthorized, `404` absent or intentionally concealed, `409` state conflict, `413` upload too large, `429` rate limited, `5xx` unexpected server failure). Do not return stack traces, secrets or database details.

## 10. Suggested project folder structure

```text
smart-campus-system/
├── ARCHITECTURE.md
├── README.md
├── .env.example
├── docs/
│   ├── api-conventions.md
│   ├── data-retention.md
│   └── deployment.md
├── frontend/
│   ├── package.json
│   ├── src/
│   │   ├── app/                 # routing, providers, access-aware navigation
│   │   ├── components/          # shared accessible UI
│   │   ├── features/            # auth, knowledge, assistant, support, admin
│   │   ├── api/                 # API client and schemas
│   │   ├── hooks/
│   │   └── styles/
│   └── public/
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── app/
│   │   ├── main.py
│   │   ├── api/v1/              # routers and dependencies
│   │   ├── core/                # settings, security, logging
│   │   ├── db/                   # session and models
│   │   ├── schemas/              # Pydantic request/response models
│   │   ├── services/             # use cases and authorization-aware logic
│   │   ├── repositories/          # persistence queries
│   │   ├── rag/                   # ingestion, retrieval, citations, providers
│   │   ├── workers/               # async processing jobs
│   │   └── integrations/          # email, storage, model providers
│   └── migrations/               # versioned database migrations
├── deploy/                       # container and environment templates
└── scripts/                      # maintenance utilities; no secrets
```

This is a future organization guide. Avoid committing credentials, student records, uploaded documents or generated local indexes.

## 11. Security, privacy and operations

- **Identity:** Use university identity provider/SSO if available and approved; otherwise use strong password hashing (Argon2id or bcrypt with suitable parameters), verified account lifecycle and secure reset flows. Require MFA for privileged staff where feasible.
- **Sessions:** HTTPS only, secure cookie flags, short idle/absolute expiry, rotation after privilege changes, CSRF defenses for cookie-authenticated mutations, and logout/revocation support.
- **Authorization:** Enforce RBAC and ownership/department/assignment checks in service logic and database queries. Test denial cases during implementation. Never trust a role or user ID supplied by the browser.
- **Input and uploads:** Validate schemas and lengths, parameterize SQL through an ORM/driver, allowlist file types, enforce size limits, malware-scan, store outside the web root and serve through authorized downloads.
- **AI:** Redact unnecessary personal information, restrict retrieval by current permissions, protect against prompt injection, validate citations, set quotas/timeouts, review provider data-retention settings and keep secrets server-side.
- **Data protection:** Classify data, minimize collection, define retention and deletion schedules with STU, encrypt transport and storage/backups, separate secrets from code, and restrict production database access. Do not place passwords, tokens or sensitive case contents in logs.
- **Audit:** Record role grants, publication/withdrawal, privileged reads where required, case assignment/status changes and configuration updates. Protect audit records from ordinary modification and limit access.
- **Infrastructure:** Keep MySQL and phpMyAdmin off public networks; use separate least-privilege database accounts; patch dependencies and hosts; protect backups; monitor failures and unusual access; document restore procedures.
- **Web/API defenses:** CORS allowlist, security headers, output encoding, CSRF protection as applicable, login/upload/AI rate limiting, request size/time limits and generic error responses.
- **Governance:** Confirm university ownership, acceptable-use rules, data processing terms, retention, accessibility expectations, records requirements and incident-response contacts before real student data is used.

## 12. Component communication and deployment path

1. The browser downloads the React application from a web host and calls FastAPI using HTTPS JSON requests.
2. FastAPI authenticates the session, resolves roles and scope, validates the request and applies business rules before accessing data.
3. The API reads/writes MySQL through a connection pool and repositories. File bytes are stored separately in private storage; MySQL keeps metadata and opaque storage keys.
4. The assistant API sends a query to the embedding adapter, searches the vector index with access filters, re-checks document permissions/status in MySQL, and passes only selected passages to the LLM adapter.
5. The API validates model output and citations, then returns a response to the browser. Minimal message and citation records may be stored according to the approved retention policy.
6. Document uploads create asynchronous jobs. A worker extracts and chunks text, creates embeddings, updates the vector index and records processing results. Errors are observable and retryable without publishing partial data.
7. Audit events and operational telemetry flow to protected logging/monitoring. Logs exclude credentials and minimize personal content.

For local development, React and FastAPI may run separately while MySQL is provided by XAMPP; configure the database host to bind locally and keep phpMyAdmin local. For a pilot or production deployment, use managed or hardened MySQL, private object storage, a backed-up vector service, HTTPS ingress, secrets management and separate API/worker processes. XAMPP/phpMyAdmin are development/administration tools, not the production architecture. Production hosting, AI provider, vector technology, SSO, email/SMS and external SIS/LMS integrations remain decisions for STU review.

## 13. Decisions needed before implementation

- Confirm the five role names, role owners and approval boundaries with STU.
- Confirm whether university SSO is available and which student/staff directory is authoritative.
- Identify approved documents, owners, publication review process and public/department/private scopes.
- Confirm the support-request categories, routing teams and privacy/retention rules.
- Select hosting, MySQL version, private file storage, vector index, embedding/LLM providers and their data handling terms.
- Decide whether conversations are retained, for how long, and how students can request deletion or correction.
- Define operational targets: expected users, availability, recovery objectives, accessibility, languages and support coverage.

---

**Approval requested:** Review this architecture document and provide approval or requested changes before implementation planning proceeds.
