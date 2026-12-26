# Shikhbe Shobai LMS — Backend (FastAPI + MySQL)

Modular REST API backend for **Shikhbe Shobai LMS**, built with **Python**, **FastAPI**, **SQLAlchemy 2.x**, **PyMySQL**, and **Alembic** on **MySQL**.

For architecture and schema blueprints, see:
- `docs/ARCHITECTURE.md`
- `docs/DATABASE_DESIGN.md`
- Root `../README.md` (Approved Requirements Baseline)

---

## 1. Prerequisites

- **Python 3.11+** (verified on Python 3.14)
- **MySQL 8.0+** (or MariaDB 10.6+ / XAMPP MariaDB 10.4.32 locally)

---

## 2. Local Setup

Run commands from the `backend/` directory:

```powershell
cd backend

# 1. Create and activate a Python virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install production and development dependencies
pip install -r requirements.txt
pip install -r requirements-dev.txt

# 3. Create your local environment file (never commit .env)
Copy-Item .env.example .env
```

---

## 3. MySQL Configuration

1. Start your local MySQL server (e.g., via XAMPP Control Panel or MySQL Windows Service).
2. Create the database with `utf8mb4` character set:

```sql
CREATE DATABASE IF NOT EXISTS shikhbe_shobai_lms
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;
```

3. Configure `backend/.env` with your local MySQL credentials:

```env
MYSQL_HOST="127.0.0.1"
MYSQL_PORT=3306
MYSQL_USER="root"
MYSQL_PASSWORD=""
MYSQL_DATABASE="shikhbe_shobai_lms"
MYSQL_CHARSET="utf8mb4"
```

> Only MySQL (`mysql+pymysql://`) connections are accepted by `app/core/config.py`.

---

## 4. Database Migrations (Alembic)

Alembic is configured in `backend/alembic.ini` and `backend/alembic/env.py` to load `settings.sqlalchemy_database_uri` dynamically from `backend/.env` and ORM metadata from `app.db.base.Base`.

```powershell
# Apply all migrations up to latest (e34c7bcfa127_create_auth_and_user_tables)
alembic upgrade head

# Check current migration revision
alembic current

# Roll back the last migration
alembic downgrade -1
```

---

## 5. Seed Initial Super Admin

To create the initial system administrator account:

```powershell
python scripts/create_admin.py --email admin@shikhbeshobai.com --password "Admin#Secure2026" --name "Super Admin"
```

---

## 6. Run the FastAPI Development Server

```powershell
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

Available API documentation:
- **Swagger UI (OpenAPI):** `http://127.0.0.1:8000/docs`
- **ReDoc:** `http://127.0.0.1:8000/redoc`

---

## 7. Endpoints Overview (Phase 2 & Phase 3)

### Public Courses Catalog (`/api/v1/courses`)
- `GET /courses`: List published and approved courses with category, level, search, and pagination.
- `GET /courses/categories`: List active course categories with course counts.
- `GET /courses/{slug}`: Full details of published course (only approved sections/lessons; non-preview video URLs redacted).

### Course & Category Administration (`/api/v1/admin`)
- `GET /admin/categories`: List all categories (active & inactive) with course counts.
- `POST /admin/categories`: Create a new course category (Admin only).
- `GET /admin/categories/{id}`: Category details.
- `PUT /admin/categories/{id}`: Update category name, description, image, or active status.
- `DELETE /admin/categories/{id}`: Delete category (blocked if courses are assigned to it).
- `GET /admin/courses`: List all courses with filtering by category, publish status, approval status, search, and pagination.
- `POST /admin/courses`: Create new official course with auto-generated unique slug. Optionally assign instructors.
- `GET /admin/courses/{id}`: Full course details including curriculum sections, lessons, and assigned instructors.
- `PUT /admin/courses/{id}`: Update course metadata, pricing, duration, and outcomes.
- `DELETE /admin/courses/{id}`: Soft-delete course (preserves historical logs and audit records).
- `POST /admin/courses/{id}/publish`: Publish course (strictly gated: requires >= 1 approved section and 1 approved lesson).
- `POST /admin/courses/{id}/unpublish`: Unpublish course immediately, hiding it from public catalog.
- `POST /admin/courses/{id}/archive`: Move course to archived status.
- `POST /admin/courses/{id}/restore`: Restore course from archive to unpublished.
- `POST /admin/courses/{id}/instructors`: Assign instructor to course with capability permissions.
- `DELETE /admin/courses/{id}/instructors/{instructor_id}`: Revoke instructor assignment immediately (preserves content).
- `GET /admin/content-reviews`: Content moderation queue (filter by status, entity type, course).
- `POST /admin/content-reviews/{revision_id}`: Review content submission (Approve or Reject with mandatory feedback >= 5 chars).

### Instructor Workspace & Curriculum Builder (`/api/v1/instructor`)
- `GET /instructor/workspace`: Instructor role authorization verification.
- `GET /instructor/courses`: List courses explicitly assigned to the calling instructor.
- `GET /instructor/courses/{id}`: Course curriculum details (blocked if caller is not assigned).
- `POST /instructor/courses/{id}/sections`: Create curriculum section.
- `PUT /instructor/sections/{id}`: Update section title/description/ordering.
- `DELETE /instructor/sections/{id}`: Delete section and its lessons.
- `POST /instructor/courses/{id}/sections/reorder`: Reorder sections within course.
- `POST /instructor/sections/{id}/submit`: Submit section module for Admin approval.
- `POST /instructor/courses/{id}/sections/{section_id}/lessons`: Create lesson inside authorized section.
- `PUT /instructor/lessons/{id}`: Update lesson (if live & published, isolates changes in pending_review revision, keeping live version intact; if draft, updates in-place).
- `DELETE /instructor/lessons/{id}`: Soft-delete lesson.
- `POST /instructor/sections/{id}/lessons/reorder`: Reorder lessons within section.
- `POST /instructor/lessons/{id}/submit`: Submit lesson draft for Admin approval.
- `GET /instructor/revisions`: List calling instructor's content submissions and feedback history.

### Authentication (`/api/v1/auth`)
- `POST /register`: Register new student account with automatic 6-digit email OTP generation.
- `POST /verify-email`: Confirm 6-digit email OTP and activate account.
- `POST /resend-verification`: Invalidate previous token and dispatch fresh verification OTP.
- `POST /login`: Authenticate with email/password, returning access token and setting HttpOnly refresh cookie.
- `POST /refresh`: Secure refresh token rotation with automated reuse detection and session invalidation.
- `POST /logout`: Revoke active refresh token and clear cookie.
- `POST /logout-all`: Invalidate all active sessions across all devices for caller.
- `POST /forgot-password`: Dispatch 6-digit password reset OTP (non-enumerating).
- `POST /reset-password`: Verify OTP, set new password, and invalidate existing sessions.
- `POST /change-password`: Authenticated password change.

### User Profile (`/api/v1/users`)
- `GET /me`: Retrieve authenticated caller's profile and identity.
- `PATCH /me`: Update editable personal profile fields (headline, bio, phone, division, portfolio).

### Administrative Management (`/api/v1/admin`)
- `GET /users`: Paginated user list with role and status filtering (Admin only).
- `PATCH /users/{id}/status`: Change user account status (active, suspended, deactivated) with self-lockout prevention (Admin only).
- `GET /audit-logs`: Audit ledger of security and account events (Admin only).

### Student Enrollment & Video Classroom (Phase 4)
- `POST /api/v1/student/enroll/{course_id}`: Self-enroll in free course (paid courses require checkout).
- `GET /api/v1/student/enrollments`: List logged-in student's active enrollments with progress.
- `GET /api/v1/student/courses/{course_id}/status`: Quick check of student enrollment status.
- `GET /api/v1/learning/courses/{slug}/classroom`: Gated video classroom view with authenticated streaming URLs and syllabus.
- `POST /api/v1/learning/progress`: Update video playback timestamp and last lesson pointer.
- `POST /api/v1/learning/lessons/{lesson_id}/complete`: Mark lesson complete/incomplete; dynamically recalculates progress_percent (auto-completes at 100%).
- `GET /api/v1/learning/lessons/{lesson_id}/materials`: Access downloadable lesson attachments (gated).
- `POST /api/v1/learning/lessons/{lesson_id}/materials`: Attach downloadable resources (Admin or assigned Instructor).
- `GET /api/v1/admin/enrollments`: Administrative enrollment search and listing with filters.
- `POST /api/v1/admin/enrollments`: Manually grant course enrollment to student (Admin only).
- `PATCH /api/v1/admin/enrollments/{id}/status`: Revoke or restore enrollment status (Admin only).

### Quizzes, MCQ Questions & Practical Assignments (Phase 5)
- `GET /api/v1/courses/{slug}/quizzes`: List published quizzes for enrolled students with personal progress.
- `POST /api/v1/quizzes/{quiz_id}/start`: Start timed exam session (sanitized questions without answer keys; retake limits enforced).
- `POST /api/v1/attempts/{attempt_id}/answer`: Save selected option choice for a question during exam.
- `POST /api/v1/attempts/{attempt_id}/submit`: Finalize exam, evaluate against answer keys, calculate marks, percentage, and pass/fail status.
- `GET /api/v1/attempts/{attempt_id}/result`: Full exam scorecard with question review, selected choices, correct answers, and educational explanations.
- `GET /api/v1/courses/{slug}/assignments`: List published practical assignments with student's latest submission status and grade.
- `POST /api/v1/assignments/{assignment_id}/submit`: Submit practical project deliverables (GitHub repo, live deployment, notes) with automatic version increments.
- `POST /api/v1/instructor/courses/{course_id}/quizzes`: Create course quiz with duration, passing grade, and retake controls (Admin or assigned Instructor).
- `GET /api/v1/instructor/courses/{course_id}/quizzes`: List workspace quizzes with submission counts.
- `GET /api/v1/instructor/quizzes/{quiz_id}`: Full quiz metadata and question hierarchy.
- `PUT /api/v1/instructor/quizzes/{quiz_id}`: Update quiz parameters or publishing state.
- `DELETE /api/v1/instructor/quizzes/{quiz_id}`: Soft-delete quiz.
- `POST /api/v1/instructor/quizzes/{quiz_id}/questions`: Add MCQ question with options and correct answer designation.
- `PUT /api/v1/instructor/questions/{question_id}`: Modify question prompt, snippet, points, or choices.
- `DELETE /api/v1/instructor/questions/{question_id}`: Delete question from quiz and recalculate total marks.
- `POST /api/v1/instructor/courses/{course_id}/assignments`: Create assignment with brief, deliverables checklist, rubric, and due date.
- `GET /api/v1/instructor/courses/{course_id}/assignments`: List assignments with submission counts.
- `PUT /api/v1/instructor/assignments/{assignment_id}`: Update assignment parameters or publishing state.
- `DELETE /api/v1/instructor/assignments/{assignment_id}`: Soft-delete assignment.
- `GET /api/v1/instructor/assignments/{assignment_id}/submissions`: List student submissions for instructor review.
- `POST /api/v1/instructor/submissions/{submission_id}/grade`: Grade student project submission with marks and qualitative feedback.

### Live Classes, Attendance & Recordings Archive (Phase 6)
- `GET /api/v1/courses/{slug}/live-classes`: List scheduled and live virtual classes for enrolled students with attendance indicators.
- `POST /api/v1/live-classes/{live_class_id}/join`: Enrolled student enters live Google Meet class; automatically records attendance (present/late).
- `GET /api/v1/courses/{slug}/recordings`: Browse archived 1080p class recordings library for enrolled students.
- `GET /api/v1/courses/{slug}/my-attendance`: View personal student attendance metrics (present, late, absent, excused counts and attendance rate).
- `POST /api/v1/instructor/courses/{course_id}/live-classes`: Schedule new live class session with Google Meet link (Admin or assigned Instructor).
- `GET /api/v1/instructor/courses/{course_id}/live-classes`: List course live classes with scheduling and lifecycle status.
- `PUT /api/v1/instructor/live-classes/{live_class_id}`: Modify scheduled timings, Google Meet link, or update status (live/completed).
- `DELETE /api/v1/instructor/live-classes/{live_class_id}`: Cancel and soft-delete a scheduled class.
- `GET /api/v1/instructor/live-classes/{live_class_id}/attendance`: Full student attendance roster with present/late/absent counts.
- `POST /api/v1/instructor/live-classes/{live_class_id}/attendance`: Batch evaluate student attendance entries (present, absent, late, excused).
- `POST /api/v1/instructor/courses/{course_id}/recordings`: Upload/attach session recording with duration metadata.
- `GET /api/v1/instructor/courses/{course_id}/recordings`: Browse all recordings in workspace.
- `PUT /api/v1/instructor/recordings/{recording_id}`: Update recording metadata, duration, or availability.
- `DELETE /api/v1/instructor/recordings/{recording_id}`: Soft delete class recording.

### Payments, Invoices, Gateway Webhook/IPN & Refunds (Phase 7)
- `POST /api/v1/payments/checkout`: Initiate checkout order (`ORD-YYYYMMDD-XXXXXX`). Auto-enrolls free courses immediately; generates gateway session for paid courses.
- `POST /api/v1/payments/verify/{order_number}`: Server-side payment verification. Enforces idempotency, marks PAID, activates student enrollment (`access_source=payment`, `status=active`), and generates VAT invoice (`INV-YYYYMMDD-XXXXXX`).
- `GET /api/v1/payments/orders/{order_number}`: Retrieve payment order status and transaction ledger.
- `GET /api/v1/payments/invoices/{invoice_number}`: Retrieve official invoice with line item breakdown and tax receipts.
- `GET /api/v1/payments/my-history`: Student's historical payments, transactions, and issued invoices.
- `POST /api/v1/payments/{order_number}/refund-request`: Student submits refund request on paid order.
- `POST /api/v1/payments/sslcommerz/ipn`: SSLCommerz Instant Payment Notification listener.
- `POST /api/v1/payments/stripe/webhook`: Stripe webhook callback listener.
- `GET /api/v1/admin/payments`: Admin view: filter and search payments by status, gateway, or student.
- `GET /api/v1/admin/refunds`: Admin view: list student refund requests with review state.
- `POST /api/v1/admin/refunds/{refund_id}/process`: Admin approves or rejects refund. Approving immediately revokes student course enrollment (`status=refunded`), cutting off classroom/lesson access.

### Certificates, Reviews & Ratings (Phase 8)
- `GET /api/v1/certificates/verify/{certificate_number}`: **Public endpoint (No auth required)**. Validates certificate authenticity, recipient student name, course title, and revocation state.
- `POST /api/v1/certificates/claim/{course_slug}`: Enrolled student claims completion certificate. Gated by 100% lesson completion requirement.
- `GET /api/v1/certificates/my-certificates`: Lists authenticated student's earned verifiable certificates.
- `POST /api/v1/admin/certificates/issue`: Admin manually issues certificate to any enrolled student.
- `POST /api/v1/admin/certificates/{certificate_id}/revoke`: Admin revokes an issued certificate with violation reason.
- `GET /api/v1/admin/certificates`: Admin lists, searches, and audits platform certificates.
- `GET /api/v1/courses/{slug}/reviews`: **Public endpoint**. Returns course reviews overview, dynamic average rating, star distribution percentages (5, 4, 3, 2, 1 stars), and approved testimonials.
- `POST /api/v1/courses/{slug}/reviews`: Enrolled student rates (1 to 5 stars) and reviews course (unenrolled students receive 403 Forbidden).
- `GET /api/v1/courses/{slug}/my-review`: Student retrieves their own review for a course.
- `GET /api/v1/admin/reviews`: Admin lists reviews with moderation filter (`pending`, `approved`, `rejected`, `hidden`).
- `POST /api/v1/admin/reviews/{review_id}/moderate`: Admin moderates review status (approve, reject, hide).
- `DELETE /api/v1/admin/reviews/{review_id}`: Admin permanently deletes spam/abusive review.

### Blogs, In-App Notifications & Platform Settings (Phase 9)
- `GET /api/v1/blogs`: **Public endpoint**. List published articles with category and tag filtering, search, and pagination.
- `GET /api/v1/blogs/categories`: **Public endpoint**. List all active blog category topics.
- `GET /api/v1/blogs/{slug}`: **Public endpoint**. View article content with author details, tags, read time, and related posts.
- `POST /api/v1/blogs/{slug}/clap`: **Public endpoint**. Register reader applause / increment claps counter.
- `POST /api/v1/blogs`: Create blog post (Instructors & Admins).
- `PUT /api/v1/blogs/{post_id}`: Update blog post content or publishing status (Author or Admin).
- `DELETE /api/v1/blogs/{post_id}`: Soft-delete blog post (Author or Admin).
- `POST /api/v1/blogs/categories`: Create blog category (Admin only).
- `PUT /api/v1/blogs/categories/{category_id}`: Update blog category details (Admin only).
- `GET /api/v1/notifications/my`: Student or Instructor in-app notification inbox.
- `GET /api/v1/notifications/unread-count`: Unread notification badge counter.
- `POST /api/v1/notifications/{id}/mark-read`: Mark single notification as read.
- `POST /api/v1/notifications/mark-all-read`: Mark all notifications as read.
- `POST /api/v1/admin/notifications/broadcast`: Broadcast announcement to all users or specific roles (Admin only).
- `GET /api/v1/admin/settings`: Retrieve key-value platform configurations (Admin only).
- `PUT /api/v1/admin/settings/{key}`: Set or update system setting (Admin only).
- `GET /api/v1/admin/audit-logs`: Inspect security and administrative audit trail (Admin only).

### Full-Stack Integration & Production Deployment (Phase 10)
- `tests/test_full_stack_lifecycle.py`: Complete user journey verification (Admin course creation -> Instructor assignment -> Live session & Quiz/Assignment configuration -> Student registration, verify & login -> Access gating 403 -> Checkout & SSLCommerz payment -> Video progress & 100% completion -> Live class join & attendance -> Quiz scoring & Assignment grading -> Certificate claim & public unauthenticated verification -> 5-star review -> In-app notifications & Admin audit trail).
- `scripts/backup_db.py`: Automated, compressed MySQL/MariaDB database backup with rolling retention pruning.
- `scripts/seed_demo_data.py`: Idempotent seed script provisioning standard platform settings, categories, demo courses with curriculum, instructors, demo students, and blog articles.
- `.env.production.example`: Production environment variables template with hardened settings.
- `docs/DEPLOYMENT_GUIDE.md`: Step-by-step VPS rollout guide covering Nginx, SSL, PM2, Gunicorn, Uvicorn, Systemd, and daily cron automation.

---

## 8. Automated Testing

Run the full automated pytest suite across all 10 phases:

```powershell
$env:PYTHONPATH="backend"
backend\.venv\Scripts\pytest backend\tests -v
```

**All 75 tests across Phase 1 through Phase 10 pass 100%** against MariaDB/MySQL:
- `test_health.py`: 9 passed
- `test_auth.py`: 17 passed
- `test_courses.py`: 7 passed
- `test_enrollment_and_learning.py`: 10 passed
- `test_assessments.py`: 6 passed
- `test_live_classes.py`: 6 passed
- `test_payments.py`: 7 passed
- `test_certificates_and_reviews.py`: 6 passed
- `test_blog_and_notifications.py`: 6 passed
- `test_full_stack_lifecycle.py`: 1 passed (Comprehensive End-to-End Platform Journey)


