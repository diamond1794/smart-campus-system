# Smart Campus Management and Student Assistance System

**Sunyani Technical University — implementation and academic documentation**  
**Status:** final documentation draft  
**Prepared:** 28 November 2026

## Abstract

The Smart Campus system is a browser-based university information and student assistance application. Its implemented stack is React, Tailwind CSS, FastAPI, SQLAlchemy, Alembic, and MySQL. It provides student registration and login, role-protected student and academic management, private university document workflows, announcements, notifications, appointments, administrator analytics and audit records. An assistant retrieves authorized document passages, cites sources, and can use an optional OpenAI-compatible embedding and response provider. Without AI credentials it falls back to local keyword retrieval and cited excerpts. Phone verification is an optional Hubtel integration; it is disabled in the current local configuration to permit immediate signup. Gmail OTP is not implemented as the active flow.

The application is a project prototype, not an STU production information system. The automated SQLite-backed API suite, static lint, frontend production compilation, and live API/MySQL readiness checks passed in the local environment. External SMS, Gmail, AI-provider reliability, production load, and deployment to a public host were not tested.

## Chapter One: Introduction

### 1.1 Background

Campus information can be spread across documents, departments and communication channels. This project provides one web interface for student-facing information and selected staff workflows, with document retrieval to help users locate approved material.

### 1.2 Problem statement

Students may need to search multiple sources for campus procedures and contact points. Staff also need controlled ways to publish information, handle appointment requests and maintain academic records. A digital portal can consolidate these tasks, provided its information is permission-aware and does not represent generated answers as official policy.

### 1.3 Aim and objectives

The aim is to build a secure, modular campus application for student assistance and university information management. Objectives are to:

- provide account registration, authentication and five role codes;
- manage student, lecturer, department, programme and course records;
- control document uploads, publication, access and downloads;
- retrieve and cite relevant permitted document chunks in chatbot answers;
- support announcements, notifications and appointments;
- provide administrator statistics, account controls and audit history.

### 1.4 Scope and limitations

The current implementation does not replace STU's student information system, LMS, payment service or official records. It does not claim an integration with those systems. Phone OTP depends on Hubtel configuration and is off by default. Email OTP is not the active registration process. AI answer generation requires an external compatible provider and credentials; keyword retrieval remains available without them. The rate limiter is process-local. Document storage is local private disk by default. Malware scanning, production deployment, penetration testing, load testing, and an official STU policy corpus are not included.

### 1.5 Roles

| Role code | Implemented responsibility |
|---|---|
| `student` | View permitted campus content, use the assistant, manage allowed profile fields, request appointments, view own notifications and appointment status. |
| `lecturer` | Manage lecturer profile and assigned academic/document workflows; handle assigned appointment requests. |
| `department_admin` | Department-scoped student and academic administration, department content and announcements. |
| `student_support_officer` | Student-support knowledge and communication workflows. |
| `system_admin` | Account and role administration, system-level analytics, audit history and broad management tasks. |

Authorization is enforced in FastAPI; frontend route guards are a usability layer only.

## Chapter Two: Literature Review

### 2.1 Information systems in higher education

University information systems combine identity, academic structures, communication and student services. A modular web application can make those services easier to reach, but it must preserve ownership, departmental boundaries and authoritative data sources. This application uses REST endpoints and relational persistence to keep these responsibilities separated by feature.

### 2.2 Role-based access control

RBAC assigns permissions through role membership. The implementation checks the authenticated user's roles on protected endpoints, with ownership or department checks where appropriate. This reduces reliance on client-side visibility controls. A production institution should map the role definitions to approved STU policy and review privileged assignments.

### 2.3 Retrieval-Augmented Generation

RAG retrieves passages from a controlled corpus and supplies them as evidence to a language model. Here, document text is extracted, chunked and optionally embedded; the API filters for accessible published documents before retrieval and returns source references. In the absence of configured AI services the system uses keyword matching and cited excerpts. Generated answers are not official decisions and depend on the completeness and currency of source material.

### 2.4 Application security

The project uses password hashing, short-lived JWT access tokens, token-version invalidation, request validation, SQLAlchemy parameterized queries, CORS origin allowlisting, private file storage, role checks, OTP attempt controls and audit events. These controls reduce common risks but do not substitute for a security assessment, TLS termination, infrastructure hardening, secret rotation, monitoring or backup-recovery exercises.

### 2.5 Design choice summary

React provides a single-page interface. FastAPI provides asynchronous-capable HTTP infrastructure and generated OpenAPI documentation. SQLAlchemy models and Alembic migrations organize persistence. MySQL stores application records; document originals are kept on private disk, while chunks and JSON embeddings reside in MySQL. The small initial corpus avoids mandatory vector infrastructure while leaving a future dedicated index as a scaling option.

## Chapter Three: System Analysis and Design

### 3.1 Requirements

**Functional:** identity and account status; five roles; student and lecturer records; department/programme/course management; documents and permissions; chatbot conversations and citations; announcements; appointments; notifications; analytics and audit logs.

**Non-functional:** least-privilege access; maintainable modules; responsive pages; validated inputs; private document storage; traceable content; configurable external providers; backup and deployment support.

### 3.2 Architecture

```mermaid
flowchart LR
  B[Browser] -->|HTTPS / JSON| R[React + Tailwind]
  R -->|Bearer JWT / REST| F[FastAPI routes]
  F --> A[Authentication + RBAC]
  F --> M[SQLAlchemy models]
  M --> D[(MySQL)]
  F --> S[Private document storage]
  F --> I[Document extraction and chunking]
  I --> D
  F --> Q[Permission-filtered retrieval]
  Q --> D
  Q --> L[Optional compatible LLM and embedding API]
  F --> H[Audit events and logs]
  F --> X[Optional Hubtel SMS]
```

The frontend calls the versioned API under `/api/v1`. The API validates requests, checks JWT state and role/record scope, performs SQLAlchemy operations, and returns JSON or authorized file responses. The configured MySQL database is separately verified at `/health/ready`.

### 3.3 Data flow diagrams

**Level 0 — context:**

```mermaid
flowchart LR
  Student[Student] -->|registration, questions, requests| System((Smart Campus System))
  Lecturer[Lecturer] -->|academic updates, appointment decisions| System
  Dept[Department administrator] -->|department records and content| System
  Support[Student support officer] -->|support content and communication| System
  Admin[System administrator] -->|user and system administration| System
  System -->|answers, notices, statuses| Student
  System -->|requests, dashboards| Lecturer
  System -->|reports and audit history| Admin
  System <-->|records| DB[(MySQL)]
  System <-->|approved source files| FS[(Private file storage)]
```

**Level 1 — primary processes:**

```mermaid
flowchart TB
  U[Users] --> P1[1. Identity and access]
  P1 <--> D1[(Users, roles, profiles)]
  U --> P2[2. Academic and campus records]
  P2 <--> D2[(Departments, programmes, courses)]
  U --> P3[3. Documents and knowledge]
  P3 <--> D3[(Document metadata and chunks)]
  P3 <--> FS[(Private originals)]
  P3 --> P4[4. Authorized RAG retrieval]
  U --> P4
  P4 --> AI[Optional AI provider]
  P4 --> D4[(Conversations and citations)]
  U --> P5[5. Announcements, appointments, notifications]
  P5 <--> D5[(Communication records)]
  Staff[Authorized staff] --> P6[6. Administration and analytics]
  P6 <--> D6[(Audit events)]
  P6 --> D1
  P6 --> D2
  P6 --> D3
```

### 3.4 Use cases

```mermaid
flowchart LR
  Student[Student] --- UC1((Register / sign in))
  Student --- UC2((View profile and academic info))
  Student --- UC3((Ask assistant and view citations))
  Student --- UC4((Request appointment))
  Student --- UC5((View announcements and notifications))
  Lecturer[Lecturer] --- UC6((Manage lecturer profile))
  Lecturer --- UC7((Manage appointment requests))
  Lecturer --- UC8((Manage permitted academic documents))
  Dept[Department administrator] --- UC9((Manage department academics))
  Dept --- UC10((Manage scoped students and announcements))
  Support[Student support officer] --- UC11((Manage support knowledge))
  Admin[System administrator] --- UC12((Manage users and roles))
  Admin --- UC13((View analytics and audit logs))
  Admin --- UC14((Manage campus records and documents))
```

### 3.5 Database and relationships

The schema is in `database/smart_campus_db.sql`; ORM definitions are in `backend/app/db/models.py`. Core relations include:

- `users` M:N `roles` through `user_roles`;
- `users` 1:0/1 `students` and `lecturers`;
- `departments` 1:N `programmes`, `courses`, and lecturers;
- `programmes` 1:N students and optional course programme links;
- `documents` 1:N `document_chunks`; documents optionally belong to a department/course and uploader;
- `users` 1:N conversations, messages, appointments, notifications and audit events;
- messages cite document chunks through citation records;
- announcements target roles and/or departments through target relations.

```mermaid
erDiagram
  USERS ||--o{ USER_ROLES : has
  ROLES ||--o{ USER_ROLES : assigned
  USERS ||--o| STUDENTS : profile
  USERS ||--o| LECTURERS : profile
  DEPARTMENTS ||--o{ PROGRAMMES : offers
  DEPARTMENTS ||--o{ COURSES : owns
  PROGRAMMES ||--o{ STUDENTS : enrolls
  PROGRAMMES ||--o{ COURSES : includes
  USERS ||--o{ DOCUMENTS : uploads
  DEPARTMENTS ||--o{ DOCUMENTS : scopes
  DOCUMENTS ||--o{ DOCUMENT_CHUNKS : contains
  USERS ||--o{ CONVERSATIONS : owns
  CONVERSATIONS ||--o{ MESSAGES : contains
  MESSAGES ||--o{ MESSAGE_CITATIONS : cites
  DOCUMENT_CHUNKS ||--o{ MESSAGE_CITATIONS : referenced
  USERS ||--o{ APPOINTMENTS : requests
  LECTURERS ||--o{ APPOINTMENTS : receives
  USERS ||--o{ NOTIFICATIONS : receives
  USERS ||--o{ AUDIT_LOGS : acts
```

### 3.6 RAG sequence

```mermaid
sequenceDiagram
  participant Staff
  participant API
  participant Store as Private storage
  participant DB as MySQL
  participant Model as Optional AI provider
  participant Student
  Staff->>API: Upload approved-format file
  API->>Store: Save random private key
  API->>DB: Save metadata and audit event
  Staff->>API: Publish and prepare for assistant
  API->>Store: Read original
  API->>Model: Optional embeddings
  API->>DB: Save chunks and vectors
  Student->>API: Ask question (JWT)
  API->>DB: Filter published accessible chunks
  API->>Model: Optional question embedding and grounded response
  API->>DB: Save conversation, answer and citations
  API-->>Student: Answer or abstention plus sources
```

### 3.7 API structure

OpenAPI is served at `/docs`. Implemented route families include `/auth`, `/students`, `/lecturers`, `/administrators`, `/departments`, `/programmes`, `/courses`, `/documents`, `/chatbot`, `/announcements`, `/appointments`, `/notifications`, and `/analytics`, all under `/api/v1`.

## Chapter Four: Implementation and Testing

### 4.1 Implemented stack and structure

- Frontend: React, JavaScript, React Router, Tailwind CSS, Vite.
- Backend: Python, FastAPI, Pydantic, SQLAlchemy, PyMySQL, Alembic.
- Database: MySQL; phpMyAdmin/XAMPP can host local development.
- Retrieval: PDF/DOCX/TXT extraction, chunking and optional embeddings; keyword fallback.
- Security: Argon2-backed recommended password hashing, JWT and token version, role/ownership checks, request validation, rate limits, private storage and audit events.

### 4.2 Test execution results

Results from the local environment on 28 November 2026:

| Check | Result |
|---|---|
| Backend pytest suite | 18 passed, 0 failed |
| Ruff (`ruff check app`) | Passed |
| Frontend production build (`npm run build`) | Passed |
| API liveness `/health/live` | `{"status":"ok"}` |
| API + database readiness `/health/ready` | `{"status":"ready","database":"connected"}` |
| Test warning | Starlette reports legacy `httpx` use in `TestClient`; tests still pass. |

The test suite exercises route health and public endpoints, authentication failures and registration/OTP logic with mocked delivery, role restrictions, student permissions, academic management, document validation/download/permissions, document extraction/embedding path with mocks, chatbot behavior with controlled provider responses, appointment and notification behavior, and rate limiting. See `backend/tests/test_api.py` and `backend/tests/test_document_ingestion.py` for executable cases.

**Not independently verified:** live Gmail delivery (not the active OTP mechanism); live Hubtel SMS delivery with real credentials; real external AI model quality/availability; production MySQL data set behavior beyond the live readiness query; browser-based manual interaction on every device; public deployment, load/performance, malware scanning, disaster recovery, and penetration testing. Automated API tests use an isolated SQLite test database. OTP delivery tests mock external transport. Do not interpret passing unit/API tests as a production security certification.

### 4.3 Test-case summary

| Area | Expected behavior | Verification |
|---|---|---|
| Registration and validation | Valid student data creates a student-only account; duplicate IDs and invalid input are rejected. | Automated API tests; OTP sender mocked where enabled. |
| OTP | Expiry, attempts, cooldown and verification are enforced when enabled. | Automated tests use deterministic codes; no live provider sent. |
| Login/JWT | Invalid credentials rejected; active account gets token; logout/status version invalidates token. | Automated API tests. |
| RBAC | Unauthorized role receives 403 or 401 on protected routes. | Automated API tests. |
| Student/academic management | Owner and department boundaries are enforced; authorized updates persist. | Automated API tests. |
| Documents | Type, size, permissions, download and archive constraints apply. | Automated tests using temporary private storage. |
| Retrieval/chat | Accessible sources are cited; history and access restrictions apply; fallback/provider paths are controlled. | Automated API tests with local test data and mocked providers. |
| Appointments/notifications | Scope and status transitions are validated; relevant notifications are created. | Automated API tests. |
| Database connection | Readiness query connects to configured MySQL. | Live `/health/ready` returned connected. |
| Frontend | Production bundle compiles. | Vite production build. |

### 4.4 User manual

1. Open the frontend URL supplied by the operator.
2. Register as a student with a unique student ID, email, programme interest, level and password. In current local mode OTP is disabled, so the account is created active. If OTP is enabled, configured Hubtel delivery and phone verification are required.
3. Sign in using email or student ID and password.
4. Use the dashboard navigation for profile, courses, resources, appointments, announcements, notifications and the assistant according to assigned role.
5. In the assistant, ask a concise campus question. Review displayed source citations; treat answers as guidance from available documents, not as official policy.
6. Students can request future appointments with listed lecturers and track the status from their dashboard.
7. Sign out to invalidate the current token. The in-memory browser session is not retained after a full page reload.

### 4.5 Administrator manual

1. Administrators are provisioned by an authorized system administrator; public signup cannot request privileged roles.
2. Use **Accounts and roles** to search/filter accounts, review verification/status, change account state and assign/revoke one of the canonical roles. The final active system administrator is protected from removal or suspension.
3. Use academic and department screens only for records within assigned authority.
4. Upload PDF, DOCX or TXT documents within the configured size limit. Review metadata and access scope, publish when approved, then prepare for assistant retrieval if an AI provider is configured.
5. Use **Analytics** for date-filtered summaries and **Audit logs** to inspect recorded administrative/auth/content events.
6. Restrict administrator account access, review audit history, protect backups and never share the server `.env` file.

## Chapter Five: Summary, Conclusion and Recommendations

### 5.1 Summary

The repository contains a modular full-stack implementation with five role codes, MySQL persistence, protected API modules, document management, communication workflows, analytics and a document-grounded assistant. Automated tests and local runtime checks passed as summarized above.

### 5.2 Conclusion

The implemented project provides a testable foundation for campus services and controlled document retrieval. Readiness for official university use depends on institutional review of data and permissions, provider setup, production infrastructure, operational safeguards and acceptance testing by STU.

### 5.3 Recommendations

- Obtain STU approval for role definitions, records, retention, official policies and access scopes.
- Configure production secrets, HTTPS, secure hosting, database least privilege and centralized logs.
- Use Redis/shared rate limiting and private object storage for multiple API instances.
- Configure and validate Hubtel before enabling phone OTP; do not enable Gmail OTP because that flow is not implemented.
- Configure an approved AI provider, evaluate answer quality on an approved corpus and monitor abstentions/citations.
- Add malware scanning and content review before publication.
- Perform browser accessibility checks, load testing, backup restoration drills and independent security testing.
- Establish a supported migration and release process and monitor provider failures.

## References

1. FastAPI documentation, https://fastapi.tiangolo.com/.
2. SQLAlchemy 2.0 documentation, https://docs.sqlalchemy.org/.
3. Alembic documentation, https://alembic.sqlalchemy.org/.
4. MySQL 8.4 Reference Manual, https://dev.mysql.com/doc/refman/8.4/en/.
5. Lewis, P. et al. (2020). “Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks.” *NeurIPS 2020*.
6. OWASP, *Application Security Verification Standard*, https://owasp.org/www-project-application-security-verification-standard/.
