# Shikhbe Shobai LMS — Backend Architecture

> **Source of Truth:** Root `README.md` (Approved Requirements Baseline)  
> **Stack:** Python + FastAPI + REST API + MySQL (SQLAlchemy 2.x + PyMySQL + Alembic)

---

## 1. Architectural Principles

1. **Strict Separation of Concerns:** HTTP routing (`api/`), validation (`schemas/`), domain rules (`services/`), persistence (`models/` + `db/`), and external providers (`integrations/` + `storage/`) are isolated into independent packages.
2. **Server-Side Security First:** Authentication, role checks, Instructor course assignment verification, Admin approval gating, and Student enrollment/visibility checks are enforced in FastAPI dependencies and service queries—never delegated solely to frontend UI guards.
3. **MySQL Only:** Configuration validates that only `mysql+pymysql://` connections are accepted (`utf8mb4` encoding, `InnoDB` transactional storage engine).
4. **Frontend Preservation:** The completed Next.js App Router frontend (JavaScript/JSX + Tailwind CSS) remains untouched at the repository root. The backend exposes versioned REST endpoints under `/api/v1` with CORS configured for the Next.js origin.

---

## 2. Folder Structure

```text
backend/
├── .env.example                 # Placeholder env vars only (safe to commit)
├── README.md                    # Setup, MySQL, migration, and run guide
├── requirements.txt             # Production dependencies
├── requirements-dev.txt         # Testing dependencies
├── alembic.ini                  # Alembic configuration (credentials loaded via env)
├── alembic/
│   ├── env.py                   # Dynamic settings + Base.metadata hookup
│   ├── script.py.mako           # Migration file template
│   └── versions/                # Versioned MySQL migration scripts
├── docs/
│   ├── ARCHITECTURE.md          # This document
│   └── DATABASE_DESIGN.md       # Normalized MySQL schema & ER diagram
├── app/
│   ├── main.py                  # FastAPI app factory, lifespan, CORS, error handlers
│   ├── core/
│   │   ├── config.py            # Pydantic Settings (MySQL-only URI validation)
│   │   ├── logging.py           # Structured stdout logging (no secrets)
│   │   ├── exceptions.py        # Global standardized JSON error envelope
│   │   └── security_headers.py  # Baseline HTTP security headers middleware
│   ├── db/
│   │   ├── base.py              # DeclarativeBase, MySQL naming conventions, TimestampMixin
│   │   └── session.py           # Pooled SQLAlchemy engine, SessionLocal, get_db, DB ping
│   ├── api/
│   │   └── v1/
│   │       ├── router.py        # Central v1 router registry
│   │       └── endpoints/       # One router module per domain (health, auth, courses, ...)
│   ├── models/                  # SQLAlchemy 2.x ORM models (Phase 2+)
│   ├── schemas/                 # Pydantic v2 request/response DTOs
│   ├── services/                # Business logic, state machines, transactions (Phase 2+)
│   ├── integrations/            # SSLCommerz, Stripe, SMTP Email, Google Meet helpers
│   ├── storage/                 # Validated file upload & access-controlled serving
│   └── utils/                   # Pure helper functions (slugs, pagination, etc.)
└── tests/                       # Pytest API, RBAC, approval, and security tests
```

---

## 3. Request Lifecycle & Layered Enforcement

```mermaid
flowchart LR
    NextJS["Next.js Frontend (JSX)"] -->|"REST JSON + Bearer JWT"| Middleware["CORS + Security Headers + Rate Limiter"]
    Middleware --> Router["FastAPI Router (/api/v1/*)"]
    Router --> Schemas["Pydantic Input Validation"]
    Schemas --> AuthDeps["Auth & RBAC Dependencies"]
    AuthDeps --> Service["Domain Service Layer"]
    Service -->|"Atomic Transactions"| ORM["SQLAlchemy 2.x ORM"]
    ORM --> MySQL["MySQL 8 (InnoDB, utf8mb4)"]
    Service --> Audit["Audit Log Service"]
    Service --> Integrations["SSLCommerz / Stripe / Email / Storage"]
```

### Mandatory Authorization Gates (Enforced in `core/` & `services/`)
- **`require_roles("admin")`**: Protects course creation, Instructor assignment/unassignment, content approval/rejection/publishing, payment/refund administration, user management, review moderation, settings, and audit logs.
- **`require_assigned_instructor(course_id)`**: Executes on every Instructor course-management endpoint, verifying an active (`status = 'active'`, `revoked_at IS NULL`) assignment row in `course_instructors` and checking the granted permission flags. Immediate revocation blocks subsequent requests while keeping historical content and audit records intact.
- **`require_student_course_access(course_id)`**: Verifies active user status + active enrollment (or explicit authorization) + `course.status = 'published'` + requested content `approval_status = 'approved'` and `publish_status = 'published'`. Direct ID guessing for `draft`, `pending_review`, `rejected`, or `unpublished` items returns `403`/`404`.

---

## 4. Content Approval & Versioning Architecture (Phase 3+)

Instructor-authored or Instructor-edited content (course outlines, sections, lessons, materials, quizzes, assignments) passes through a strict server-side state machine:

```text
draft -> pending_review -> approved -> published
                       \-> rejected -> (instructor revises) -> pending_review
published <-> unpublished (Admin control)
```

- **Preserving Published Versions:** When an Instructor edits already-published content, the pending revision is stored in `content_revisions` (state `pending_review`) while the live approved/published record remains visible to enrolled students until Admin approves and publishes the replacement.
- **Auditability:** Every submission, approval, rejection (with mandatory reason/feedback), edit, publish, unpublish, and removal is recorded in both `content_revisions` and `audit_logs`.

---

## 5. Security & API Standards

- **Consistent Error Envelope:** All `4xx`/`5xx` errors return `{ "success": false, "error": { "code": "...", "message": "...", "details": ... } }` without stack traces or credentials.
- **Payment Integrity:** SSLCommerz and Stripe transactions are verified server-side against gateway validation/webhook signatures inside a MySQL database transaction with idempotency keys (`gateway_transaction_id` unique constraints) so duplicate callbacks never create duplicate enrollments. Card numbers and CVVs are never persisted.
- **Secure Uploads:** File uploads validate MIME type, file extension, size limits, and randomized storage keys; private course assets and recordings are served only after server-side enrollment/role verification.
- **Secrets Management:** All keys live in `backend/.env` (gitignored); only `backend/.env.example` with placeholders is committed.

---

## 6. Frontend Integration Strategy (Phase 9)

When connecting the completed Next.js frontend to this backend:
1. Introduce a thin JavaScript API client (`lib/api.js`) reading `NEXT_PUBLIC_API_BASE_URL` from `.env.local`.
2. Connect existing pages and components incrementally without altering layouts, Tailwind theme tokens, colors, typography, or responsiveness.
3. Replace static `data/*.js` fixtures with live API calls and add minimal loading, empty, success, and error states.
4. Keep all frontend code in JavaScript/JSX (`.js`/`.jsx`)—never introduce TypeScript.

---

## 7. Dependency Roadmap & Phase Status

| Phase | Status | Libraries (with Technical Purpose) |
| :--- | :--- | :--- |
| **Phase 1: Foundation** | **Completed** | `fastapi`, `uvicorn[standard]`, `pydantic`, `pydantic-settings`, `python-dotenv`, `SQLAlchemy`, `PyMySQL`, `cryptography`, `alembic`, `pytest`, `httpx` |
| **Phase 2: Authentication & Authorization** | **Completed** | `argon2-cffi` (memory-hard Argon2id password hashing), `pyjwt` (HS256 access & refresh token signing), `email-validator` (strict RFC-compliant email validation), `python-multipart` |
| **Phase 3: Course & Curriculum Management** | **Completed** | Course metadata, curriculum sections/lessons, instructor assignment with immediate revocation, moderation approval workflow, content version isolation |
| **Phase 4: Enrollment & Video Learning Progress** | **Completed** | Gated classroom access control, student free self-enrollment, admin manual enrollment grants, revocation enforcement, video playback tracking, dynamic progress calculation and auto-completion |
| **Phase 5: Quizzes & Practical Assignments** | **Completed** | Timed MCQ exams, automated grading and scorecards, retake limits, multi-version assignment submissions, rubric evaluation and instructor feedback |
| **Phase 6: Live Classes & Attendance** | **Completed** | Google Meet session scheduling, auto-join attendance tracking, faculty attendance roster and batch evaluation, recordings library |
| **Phase 7: Payments, Invoices & Refunds** | **Completed** | Checkout orders (`ORD-YYYYMMDD-XXXXXX`), dual gateway support (SSLCommerz, Stripe), server-side verification, idempotent automated enrollment activation, official VAT receipts & invoices (`INV-YYYYMMDD-XXXXXX`), student refund requests, admin review with immediate access revocation |
| **Phase 8: Certificates & Reviews** | **Completed** | Verifiable completion certificates (`CERT-YYYYMMDD-XXXXXX`), 100% curriculum completion claim gating, public certificate verification (no auth), student star ratings (1-5) and testimonials, dynamic average rating calculation and star distribution breakdown, admin review moderation (approve, reject, hide) |
| **Phase 9: Blogs, Notifications & Settings** | **Completed** | Blog/CMS management (categories, articles, claps, tags, reading time), in-app notifications inbox & unread badge counters, admin announcement broadcast, system settings key-value store, audit trail inspection |
| **Phase 10: Full-Stack Integration & Deployment Readiness** | **Completed** | Full user journey E2E test suite (100% pass across 75 tests), frontend UI wiring (Header notifications badge, Blog details live claps & post sync, Student announcements), Next.js production build (30/30 pages prerendered), production env template (`.env.production.example`), automated database backup script (`scripts/backup_db.py`), demo & initial data seeder (`scripts/seed_demo_data.py`), and comprehensive production deployment guide (`docs/DEPLOYMENT_GUIDE.md`) |
