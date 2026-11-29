# Smart Campus System

AI-Powered Smart Campus Management and Student Assistance System for Sunyani Technical University.

See [ARCHITECTURE.md](ARCHITECTURE.md) for the approved architecture, roles, data model, diagrams, API outline, RAG design and security requirements.

School project work for Sunyani Technical University.

## Project status

The repository contains an implemented full-stack prototype with student and academic administration, documents, announcements, notifications, appointments, administrator analytics and audit logs. It includes permission-filtered RAG retrieval, with optional external embedding and answer generation. Phone OTP is optional and disabled by default in local development; Gmail SMTP supports email verification and password-reset codes when configured. Review `docs/TEST_REPORT.md` for verified local checks and limits before treating this as production-ready.

## Final documentation

- [Academic documentation, system design, diagrams, test cases and user/admin manuals](docs/FINAL_PROJECT_DOCUMENTATION.md)
- [Deployment and operations guide](docs/DEPLOYMENT_GUIDE.md)
- [Executed test report and verification limits](docs/TEST_REPORT.md)
- [Architecture planning document](ARCHITECTURE.md)

## Development prerequisites

- Node.js and npm compatible with the selected Vite release.
- Python 3.11 or newer and `pip`.
- A local MySQL-compatible database (XAMPP can provide one for development).

Create a local `.env` from `.env.example`, import [`database/smart_campus_db.sql`](database/smart_campus_db.sql) in phpMyAdmin, then configure a dedicated database account with least privilege. Do not expose phpMyAdmin or MySQL to the public internet.

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

### Backend

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e .
uvicorn app.main:app --reload
```

See [backend/README.md](backend/README.md) for API setup, migrations, authentication and endpoint details. OpenAPI docs are available at `http://127.0.0.1:8000/docs`; `/health/ready` checks the database connection.
