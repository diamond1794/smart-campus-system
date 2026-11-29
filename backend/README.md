# FastAPI backend

The API is organized by business area under `app/api/routes/`. It uses SQLAlchemy 2, Pydantic 2, PyMySQL, dotenv-backed settings, Alembic, bearer JWT authentication and role checks.

## Install

From the repository root, copy `.env.example` to `.env` and set `DATABASE_URL` for the local MySQL account, for example:

```text
mysql+pymysql://campus_app:your_password@127.0.0.1:3306/smart_campus_db
```

Do not use a database administrator account for the application. In PowerShell:

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e ".[dev]"
```

Import `database/smart_campus_db.sql` through phpMyAdmin first. The SQL file creates the tables and the five role codes. It does not create an application database user; create one locally with only the permissions the API needs. Configure Hubtel SMS credentials in the root `.env` when phone OTP verification is enabled. If the database was already imported from the earlier schema, run `alembic stamp 0001_sql_baseline` followed by `alembic upgrade head` to add later fields. If you import the updated SQL file, use `alembic stamp head` instead.

For Gmail, keep `SMTP_USERNAME`, `SMTP_APP_PASSWORD`, and `SMTP_FROM_EMAIL` only in the server-side root `.env`. Use a Google App Password for the sending account. Also set independent random values for `JWT_SECRET_KEY` and `OTP_PEPPER`; do not commit `.env` or put these values in the React app. Email verification codes expire after ten minutes, are HMAC-hashed with the server pepper, allow five wrong attempts, and have a 60-second resend cooldown by default. The built-in rate limiter is process-local; use a shared store such as Redis when running multiple API workers.

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Docs: `http://127.0.0.1:8000/docs` and `http://127.0.0.1:8000/redoc`. Liveness is `/health/live`; `/health/ready` checks MySQL connectivity.

## Migrations

The initial schema is installed from the reviewed SQL file. After that installation, run `alembic stamp head` to mark the SQL baseline. Alembic is configured and the baseline revision is included. Before using `--autogenerate` for a later schema change, reconcile the ORM metadata with every SQL column/type in `database/smart_campus_db.sql`; review every generated migration before applying it. Do not run `alembic downgrade` against a database with data without a backup and a reviewed recovery plan.

## Authentication and roles

Student registration is available at `POST /api/v1/auth/register`; it creates only a student role and sends a six-digit Gmail SMTP verification code when `OTP_VERIFICATION_ENABLED=true`. Verify with `POST /api/v1/auth/verify-email`, or request a resend with `POST /api/v1/auth/resend-email-otp`. Login at `POST /api/v1/auth/login` accepts `{ "identifier": "email or student ID", "password": "..." }` and returns a short-lived bearer token after email verification. Password recovery sends a six-digit Gmail SMTP code through `POST /api/v1/auth/forgot-password`; submit it with the new password to `POST /api/v1/auth/reset-password`. Reset codes are hashed, rate-limited, expire, and can be used once. `/auth/logout` invalidates the user's existing access tokens. Use **Authorize** in Swagger with the token. `GET /api/v1/auth/me` returns the current account. Public registration cannot assign privileged roles.

The frontend API base defaults to `http://127.0.0.1:8000/api/v1`. To change it, copy `frontend/.env.example` to `frontend/.env` and set `VITE_API_BASE_URL`. The access token is kept in React memory and is not written to local storage; refreshing the page requires signing in again.

Role codes: `student`, `lecturer`, `department_admin`, `student_support_officer`, `system_admin`. Protected operations enforce role checks on the API. Production must set a unique `JWT_SECRET_KEY` of at least 32 characters and configure allowed origins explicitly.

## Document uploads

Documents are uploaded with `POST /api/v1/documents` as multipart form data. The API accepts PDF, DOCX, and UTF-8 TXT files up to `DOCUMENT_MAX_UPLOAD_BYTES` (20 MB by default). Original files are kept under `DOCUMENT_STORAGE_DIR`, outside the frontend's public folder, using random names. Do not expose that directory through a web server. Downloads go through an API endpoint that checks publication status and document access scope.

Set `DOCUMENT_STORAGE_DIR` to a private disk path with enough backup space. Local disk storage works for one API server; use private shared object storage before running multiple API instances. Upload metadata, categories, checksums, processing state, and audit history are stored in MySQL. Uploads remain pending review until published. An authorized reviewer can then use **Prepare for assistant** or `POST /api/v1/documents/{id}/process` to extract PDF, DOCX, or TXT text, clean and chunk it, generate embeddings, and save the chunk text and JSON vectors in `document_chunks`. Reprocess failed documents from the same management screen. Existing chat citations prevent replacement of chunks they refer to.

For live semantic retrieval and generated answers, set `AI_API_BASE_URL`, `AI_API_KEY`, `AI_EMBEDDING_MODEL`, and `AI_CHAT_MODEL` in the root `.env`. The API key stays server-side. The implementation uses OpenAI-compatible `/embeddings` and `/responses` endpoints. Chunk sizing and retrieval count can be adjusted with `AI_CHUNK_CHARS`, `AI_CHUNK_OVERLAP`, and `AI_RETRIEVAL_TOP_K`. Without provider credentials, document embedding reports a clear processing error; chat uses local keyword matching and returns cited excerpts or abstains when no matching accessible source is available. The API does not make up campus rules.

Document access scopes are applied inside the retrieval query before content is supplied to the answer model. Conversation history belongs to its signed-in user, and citations that are no longer accessible are withheld with the previous answer redacted. Source content is treated as untrusted evidence in the model instruction, which tells the assistant to ignore instructions inside documents and answer only from the supplied excerpts. MySQL JSON vectors are ranked in the API process, which fits a small initial corpus; larger deployments can replace this with a dedicated vector index while retaining the document permission filter.

## API status and scope

The modules cover authentication, students, lecturers, administrators, departments, programmes, courses, documents, RAG chatbot, announcements, appointments, notifications and analytics. Text extraction supports PDF, DOCX, and TXT. Malware scanning is not included; review documents before publishing them.

## Announcements, notifications, and appointments

Announcements support public, all-account, department, student/lecturer group, and specific-role audiences. Department administrators are limited to their assigned department. Only system administrators can publish announcements; department administrators and student-support officers can submit drafts for administrator review. `GET /api/v1/announcements/manage` lists editable records for authorized staff, `PATCH /api/v1/announcements/{id}` edits them, `POST /api/v1/announcements/{id}/publish` publishes drafts and creates in-app notifications for matching active accounts, and `DELETE /api/v1/announcements/{id}` archives the record while keeping its audit trail. Academic reminders use `announcement_type: "academic_reminder"` and appear as that notification type.

In-app notifications are stored in MySQL and listed through `/api/v1/notifications`; each user can only mark their own notifications as read. Appointment requests require an active lecturer and future start/end times. The API rejects reversed intervals and overlapping requests for a lecturer. Assigned lecturers and authorized department administrators can confirm, reject, complete, or close requests; status changes notify the student, and new requests notify both the lecturer and student. The student dashboard shows the active lecturer directory, request form, and appointment status; staff views include the requesting student's name.

For a database already at migration `0005_ai_rag_storage`, run `alembic upgrade head` to apply `0006_communication_targets`, which widens announcement audience values, adds announcement type, and adds the rejected appointment state. If importing the updated SQL schema into a fresh database, stamp the current Alembic head after import as described above.

The ORM mappings target the tables in `database/smart_campus_db.sql`. The SQL script must be imported before database-backed routes can work. An absent MySQL server cannot be replaced by `/health/live`; use `/health/ready` to confirm a real connection.
