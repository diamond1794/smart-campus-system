# Deployment and Operations Guide

This guide prepares the current Smart Campus application for a controlled deployment. It does not deploy the application or change a live database. Obtain institutional approval and take verified backups before any production migration.

## 1. Current deployment shape

- Frontend build output: `frontend/dist/`; serve as a static SPA with history fallback.
- Backend: ASGI FastAPI application `app.main:app` from the `backend` directory.
- Database: MySQL database `smart_campus_db`.
- Original documents: private disk directory configured by `DOCUMENT_STORAGE_DIR`; never expose it as a static web path.
- Optional integrations: Hubtel SMS for phone verification and OpenAI-compatible embedding/chat endpoints.
- Gmail OTP is not implemented as the active flow. `SMTP_*` settings in the sample environment should not be treated as a working OTP feature.

## 2. Production prerequisites

1. A supported Linux host or container platform with TLS termination and firewall rules.
2. MySQL 8.x reachable privately from the API host. phpMyAdmin is an administration tool, not a public application dependency.
3. Python version satisfying `backend/pyproject.toml` (Python 3.11+), Node.js compatible with the pinned Vite release, and a reverse proxy/static host.
4. Private persistent storage for documents and backups.
5. Unique strong production secrets and approved provider accounts.

## 3. Environment configuration

Copy root `.env.example` to a secret-managed server-side `.env`. Never commit or serve it. Use a separate production database account with only the required database privileges. Key names:

| Variables | Purpose |
|---|---|
| `APP_ENV`, `API_HOST`, `API_PORT`, `API_PREFIX`, `FRONTEND_ORIGINS`, `LOG_LEVEL` | Runtime mode, bind address, API prefix, browser-origin allowlist and logs. |
| `DATABASE_URL` | MySQL SQLAlchemy URL. URL-encode special characters in credentials. |
| `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `ACCESS_TOKEN_MINUTES` | Signed bearer access tokens. Use a unique random secret of at least 32 characters. |
| `OTP_PEPPER`, `OTP_VERIFICATION_ENABLED`, `OTP_EXPIRY_MINUTES`, `OTP_RESEND_COOLDOWN_SECONDS`, `OTP_MAX_ATTEMPTS` | Phone OTP configuration. Use independent random pepper; enabling OTP requires working Hubtel credentials. |
| `HUBTEL_CLIENT_ID`, `HUBTEL_CLIENT_SECRET`, `HUBTEL_SENDER_ID`, `HUBTEL_SMS_URL` | Server-side Hubtel SMS integration. Obtain approved live credentials and sender ID from Hubtel. |
| `DOCUMENT_STORAGE_DIR`, `DOCUMENT_MAX_UPLOAD_BYTES` | Private storage path and upload cap. Persist and back up this directory. |
| `AI_API_BASE_URL`, `AI_API_KEY`, `AI_EMBEDDING_MODEL`, `AI_CHAT_MODEL`, `AI_CHUNK_CHARS`, `AI_CHUNK_OVERLAP`, `AI_RETRIEVAL_TOP_K` | Optional compatible AI endpoint and RAG settings. Keep the key on the API host. |

Before starting with `APP_ENV=production`, verify unique secrets, exact HTTPS frontend origin(s), non-root database credentials, private storage permissions, and provider credentials. Do not use wildcard CORS. The project rate limiter is process-local; deploy one API process until shared rate limiting (for example Redis) is implemented. Set a trusted proxy configuration at the hosting layer and do not trust client-forwarded IP headers without proxy controls.

For the browser build, create `frontend/.env` from `frontend/.env.example` and set `VITE_API_BASE_URL` to the public HTTPS API prefix (for example `https://api.example.edu/api/v1`). This value is public client configuration; do not put secrets in it. Rebuild after changing it.

## 4. Database initialization and migrations

### Fresh database

1. Create `smart_campus_db` and a least-privilege application account.
2. Import `database/smart_campus_db.sql` through phpMyAdmin or the MySQL client.
3. Configure `DATABASE_URL`.
4. From `backend`, run `alembic stamp head` only when the imported SQL is the current schema matching the migration head.
5. Start the API and verify `/health/ready`.

### Existing database

1. Pause writes or schedule a maintenance window.
2. Export and verify a backup before changes.
3. Inspect the current Alembic version and actual schema. For an earlier compatible schema, follow `backend/README.md`; do not stamp head unless the schema really matches it.
4. Apply reviewed changes with `alembic upgrade head`.
5. Verify readiness and key application flows before reopening writes.

Do not run downgrade or overwrite import on a populated production database without a reviewed recovery plan. SQL baseline import and Alembic migration are different initialization paths; do not apply both blindly.

## 5. Backend installation and startup

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e .
alembic current
uvicorn app.main:app --host 127.0.0.1 --port 8000 --workers 1
```

Use a service manager or container orchestrator for production process supervision, restart policy, log rotation and health probes. Bind the application to a private interface behind the TLS reverse proxy. Keep Swagger/OpenAPI endpoints restricted or disabled according to the institution's production policy.

## 6. Frontend build and hosting

```powershell
cd frontend
npm ci
npm run build
```

Publish only `frontend/dist/` to a static host with HTTPS, compression, correct SPA fallback to `index.html`, and security headers. Permit the deployed frontend origin in `FRONTEND_ORIGINS`. Confirm API host, CORS, TLS certificate and static route fallback after deployment.

## 7. Database export and backups

The repository includes the schema/import file `database/smart_campus_db.sql` and a dated pre-compatibility backup under `database_backups/`. These are not a substitute for a current backup of production records. Create a fresh backup before each migration and regularly thereafter.

Example (run in a protected shell; prompt for password rather than placing it in command history):

```powershell
mysqldump --single-transaction --routines --triggers --events --host=127.0.0.1 --user=backup_user smart_campus_db > smart_campus_db_YYYYMMDD_HHMM.sql
```

For XAMPP, use its `mysqldump.exe` from the MySQL `bin` directory or phpMyAdmin **Export → Custom → SQL**. Store SQL backups encrypted with restricted access and outside the web root. Back up private document storage alongside MySQL, preserve keys separately, define retention, and test restore into an isolated database. SQL-only backups do not contain original uploaded file bytes.

## 8. Installation of developer dependencies

```powershell
cd backend
python -m pip install -e ".[dev]"
cd ..\frontend
npm ci
```

Pin runtime versions, use lock files, and scan/update dependencies through the institution's approved process.

## 9. Operational security checklist

- Enforce HTTPS and secure TLS settings.
- Keep MySQL, phpMyAdmin, storage and internal logs off the public network.
- Restrict CORS to deployed frontends; set independent production JWT and OTP secrets.
- Create least-privilege database/service accounts and separate backup credentials.
- Protect `.env`, AI and Hubtel credentials with a secret manager; rotate after exposure or staff changes.
- Restrict file storage permissions and add malware scanning before public deployment.
- Keep admin role assignments and audit-log access limited; monitor privileged changes.
- Use shared rate limiting before horizontal scaling; current limiter is in-process.
- Configure monitoring, alerting, retention, incident response and tested backups.
- Confirm all imported university content is approved and current; review AI output and citations.
- Run accessibility, privacy, load and independent security testing before production acceptance.

## 10. Deployment smoke checks

After deployment, verify `/health/live` and `/health/ready`; open `/docs` only if permitted; sign in using an approved test account; confirm unauthorized role requests are rejected; upload and download a harmless test document using private storage; check that a published document is retrievable only by permitted users; verify announcements, notification ownership and appointment transitions; inspect audit events; then remove test data using the approved retention process.

Do not perform these checks against production student records without explicit institutional authorization and a test plan.
