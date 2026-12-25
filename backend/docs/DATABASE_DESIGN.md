# Shikhbe Shobai LMS — Initial MySQL Database Architecture

> **Database Engine:** MySQL 8.0+ (`ENGINE=InnoDB`, `DEFAULT CHARSET=utf8mb4`, `COLLATE=utf8mb4_unicode_ci`)  
> **Migration Tool:** Alembic (`backend/alembic/`)  
> **Status:** Initial normalized schema blueprint (tables will be implemented via Alembic migrations phase-by-phase starting in Phase 2).

---

## 1. Entity-Relationship Overview

```mermaid
erDiagram
    users ||--o| user_profiles : has
    users ||--o{ user_tokens : owns
    users ||--o{ course_instructors : assigned_as
    users ||--o{ enrollments : enrolls_in
    users ||--o{ payments : initiates
    users ||--o{ audit_logs : performs
    users ||--o{ notifications : receives

    categories ||--o{ courses : classifies
    courses ||--o{ course_instructors : managed_by
    courses ||--o{ course_sections : contains
    course_sections ||--o{ lessons : contains
    lessons ||--o{ lesson_materials : attaches
    courses ||--o{ content_revisions : tracks_approvals

    courses ||--o{ enrollments : grants_access
    enrollments ||--o{ lesson_progress : tracks

    courses ||--o{ quizzes : includes
    quizzes ||--o{ quiz_questions : contains
    quiz_questions ||--o{ quiz_options : offers
    quizzes ||--o{ quiz_attempts : taken_by
    quiz_attempts ||--o{ quiz_answers : records

    courses ||--o{ assignments : includes
    assignments ||--o{ assignment_submissions : receives

    courses ||--o{ live_classes : schedules
    live_classes ||--o{ class_recordings : archives
    live_classes ||--o{ attendance_records : tracks

    payments ||--o{ payment_transactions : logs
    payments ||--o| invoices : generates
    payments ||--o{ refunds : may_have
    payments ||--o| enrollments : activates

    enrollments ||--o| certificates : earns
    courses ||--o{ course_reviews : rated_by

    blog_categories ||--o{ blog_posts : groups
```

---

## 2. Normalized Table Specifications

### 2.1 Identity, Roles, Profiles & Tokens (Phase 2)

| Table | Key Columns | Constraints & Indexes | Notes |
| :--- | :--- | :--- | :--- |
| `users` | `id` (BIGINT PK), `public_code` (VARCHAR 20), `email` (VARCHAR 255), `password_hash` (VARCHAR 255), `role` (`admin`, `instructor`, `student`), `status` (`pending_verification`, `active`, `suspended`, `deactivated`), `email_verified_at`, `last_login_at`, timestamps | `UNIQUE(email)`, `UNIQUE(public_code)`, `INDEX(role, status)` | Single source of truth for RBAC; `password_hash` never serialized. |
| `user_profiles` | `user_id` (BIGINT PK/FK -> `users.id`), `full_name`, `phone`, `avatar_path`, `headline`, `bio`, `portfolio_url`, `division`, `country`, timestamps | `FK(user_id) ON DELETE CASCADE` | Separates mutable profile attributes from auth identity. |
| `user_tokens` | `id` (BIGINT PK), `user_id` (FK), `token_type` (`refresh`, `email_verification`, `password_reset`), `token_hash` (CHAR 64), `expires_at`, `used_at`, `revoked_at`, `ip_address`, `user_agent`, `created_at` | `UNIQUE(token_hash)`, `INDEX(user_id, token_type, expires_at)` | Stores SHA-256 hashes only; enables real logout/refresh revocation & single-use OTP/reset tokens. |

### 2.2 Courses, Categories, Instructor Assignment & Approval Workflow (Phase 3)

| Table | Key Columns | Constraints & Indexes | Notes |
| :--- | :--- | :--- | :--- |
| `categories` | `id` (BIGINT PK), `name`, `slug`, `description`, `is_active`, timestamps | `UNIQUE(slug)`, `UNIQUE(name)` | Public catalog filtering. |
| `courses` | `id` (BIGINT PK), `category_id` (FK), `created_by_admin_id` (FK -> `users.id`), `title`, `slug`, `short_description`, `description` (LONGTEXT), `thumbnail_path`, `level` (`beginner`, `intermediate`, `advanced`), `duration_label`, `price_bdt` (DECIMAL 10,2), `discount_price_bdt` (DECIMAL 10,2 NULL), `learning_outcomes` (JSON), `requirements` (JSON), `approval_status` (`draft`, `pending_review`, `approved`, `rejected`), `publish_status` (`unpublished`, `published`, `archived`), `published_at`, `deleted_at`, timestamps | `UNIQUE(slug)`, `INDEX(category_id, publish_status)`, `INDEX(approval_status, publish_status)`, `CHECK(price_bdt >= 0)` | Only Admin creates/deletes courses. Soft-delete (`deleted_at`) preserves enrollments and history. |
| `course_instructors` | `id` (BIGINT PK), `course_id` (FK -> `courses.id`), `instructor_id` (FK -> `users.id`), `assigned_by_admin_id` (FK -> `users.id`), `can_edit_curriculum` (BOOL), `can_manage_live_classes` (BOOL), `can_upload_recordings` (BOOL), `can_grade_assessments` (BOOL), `can_manage_attendance` (BOOL), `is_active` (BOOL), `assigned_at`, `revoked_at`, `revoked_by_admin_id` (FK NULL) | `INDEX(course_id, instructor_id, is_active)`, `INDEX(instructor_id, is_active)` | Supports multiple Instructors per course & full assignment/revocation history. Revoking sets `is_active = FALSE` + `revoked_at` immediately without deleting past work. |
| `course_sections` | `id` (BIGINT PK), `course_id` (FK), `title`, `description`, `sort_order`, `approval_status`, `publish_status`, `created_by`, `updated_by`, `deleted_at`, timestamps | `INDEX(course_id, sort_order)`, `INDEX(course_id, approval_status, publish_status)` | Curriculum modules/sections. |
| `lessons` | `id` (BIGINT PK), `course_id` (FK), `section_id` (FK), `title`, `description`, `lesson_type` (`video`, `article`, `resource`), `video_storage_path`, `video_duration_seconds`, `is_preview` (BOOL), `sort_order`, `approval_status`, `publish_status`, `created_by`, `updated_by`, `deleted_at`, timestamps | `INDEX(section_id, sort_order)`, `INDEX(course_id, approval_status, publish_status)` | Student visibility requires `course.publish_status='published'` AND `lesson.approval_status='approved'` AND `lesson.publish_status='published'`. |
| `lesson_materials` | `id` (BIGINT PK), `lesson_id` (FK), `title`, `file_path`, `mime_type`, `file_size_bytes`, `approval_status`, `publish_status`, `uploaded_by` (FK), timestamps | `INDEX(lesson_id, approval_status, publish_status)` | Downloadable PDFs, starter code, slides. |
| `content_revisions` | `id` (BIGINT PK), `course_id` (FK), `entity_type` (`course`, `section`, `lesson`, `material`, `quiz`, `assignment`), `entity_id` (BIGINT), `version_number` (INT), `payload_json` (JSON), `status` (`draft`, `pending_review`, `approved`, `rejected`, `published`, `unpublished`), `submitted_by` (FK), `submitted_at`, `reviewed_by` (FK NULL), `reviewed_at`, `review_feedback` (TEXT NULL), `published_by` (FK NULL), `published_at`, timestamps | `UNIQUE(entity_type, entity_id, version_number)`, `INDEX(course_id, status)`, `INDEX(status, submitted_at)` | Preserves last approved/published content live while Instructor edits await Admin review, and records complete review history. |

### 2.3 Enrollments & Learning Progress (Phase 4 & 5)

| Table | Key Columns | Constraints & Indexes | Notes |
| :--- | :--- | :--- | :--- |
| `enrollments` | `id` (BIGINT PK), `student_id` (FK -> `users.id`), `course_id` (FK -> `courses.id`), `payment_id` (FK NULL -> `payments.id`), `access_source` (`payment`, `admin_grant`), `status` (`active`, `revoked`, `refunded`, `completed`), `progress_percent` (DECIMAL 5,2), `last_lesson_id` (FK NULL -> `lessons.id`), `enrolled_at`, `completed_at`, timestamps | `UNIQUE(student_id, course_id)`, `INDEX(course_id, status)`, `INDEX(student_id, status)` | Prevents duplicate enrollments; `last_lesson_id` powers "Continue Learning". |
| `lesson_progress` | `id` (BIGINT PK), `enrollment_id` (FK -> `enrollments.id`), `lesson_id` (FK -> `lessons.id`), `watched_seconds` (INT), `is_completed` (BOOL), `completed_at`, `last_watched_at`, timestamps | `UNIQUE(enrollment_id, lesson_id)`, `INDEX(enrollment_id, is_completed)` | Drives course completion percentage calculation. |

### 2.4 Quizzes & Assignments (Phase 5)

| Table | Key Columns | Constraints & Indexes | Notes |
| :--- | :--- | :--- | :--- |
| `quizzes` | `id` (BIGINT PK), `course_id` (FK), `section_id` (FK NULL), `title`, `description`, `duration_minutes`, `total_marks`, `passing_marks` (NULL until confirmed), `max_attempts` (NULL until confirmed), `approval_status`, `publish_status`, `created_by`, timestamps | `INDEX(course_id, approval_status, publish_status)` | Passing/retake thresholds remain configurable per Section 13. |
| `quiz_questions` | `id` (BIGINT PK), `quiz_id` (FK ON DELETE CASCADE), `question_text` (TEXT), `marks` (DECIMAL 6,2), `sort_order`, timestamps | `INDEX(quiz_id, sort_order)` | MCQ questions. |
| `quiz_options` | `id` (BIGINT PK), `question_id` (FK ON DELETE CASCADE), `option_text` (TEXT), `is_correct` (BOOL), `sort_order` | `INDEX(question_id, sort_order)` | `is_correct` is never exposed to students during an active attempt. |
| `quiz_attempts` | `id` (BIGINT PK), `quiz_id` (FK), `student_id` (FK), `attempt_number` (INT), `status` (`in_progress`, `submitted`, `expired`), `score_obtained` (DECIMAL 6,2), `percentage` (DECIMAL 5,2), `started_at`, `submitted_at`, timestamps | `UNIQUE(quiz_id, student_id, attempt_number)`, `INDEX(student_id, quiz_id)` | Supports timer enforcement and attempt history. |
| `quiz_answers` | `id` (BIGINT PK), `attempt_id` (FK ON DELETE CASCADE), `question_id` (FK), `selected_option_id` (FK NULL), `is_correct` (BOOL), `marks_awarded` (DECIMAL 6,2) | `UNIQUE(attempt_id, question_id)` | Automatic grading audit per question. |
| `assignments` | `id` (BIGINT PK), `course_id` (FK), `section_id` (FK NULL), `title`, `instructions` (LONGTEXT), `max_marks` (DECIMAL 6,2), `due_at`, `allow_resubmission` (BOOL), `approval_status`, `publish_status`, `created_by`, timestamps | `INDEX(course_id, due_at)` | Instructor/Admin managed; Student sees only approved & published. |
| `assignment_submissions` | `id` (BIGINT PK), `assignment_id` (FK), `student_id` (FK), `submission_number` (INT), `submission_url` (VARCHAR 500 NULL), `file_path` (VARCHAR 500 NULL), `notes` (TEXT NULL), `status` (`submitted`, `under_review`, `graded`, `resubmission_requested`), `marks_obtained` (DECIMAL 6,2 NULL), `feedback` (TEXT NULL), `graded_by` (FK NULL), `graded_at`, `submitted_at`, timestamps | `UNIQUE(assignment_id, student_id, submission_number)`, `INDEX(assignment_id, status)` | Full submission and resubmission history with grading feedback. |

### 2.5 Live Classes, Recordings & Attendance (Phase 6)

| Table | Key Columns | Constraints & Indexes | Notes |
| :--- | :--- | :--- | :--- |
| `live_classes` | `id` (BIGINT PK), `course_id` (FK), `instructor_id` (FK), `title`, `description`, `scheduled_start_at`, `scheduled_end_at`, `meeting_provider` (DEFAULT `'google_meet'`), `meeting_url` (VARCHAR 500), `status` (`scheduled`, `live`, `completed`, `cancelled`), `created_by`, timestamps | `INDEX(course_id, scheduled_start_at)`, `INDEX(instructor_id, scheduled_start_at)` | Approved provider: Google Meet link scheduling. |
| `class_recordings` | `id` (BIGINT PK), `course_id` (FK), `live_class_id` (FK NULL), `section_id` (FK NULL), `lesson_id` (FK NULL), `title`, `description`, `video_storage_path`, `duration_seconds`, `file_size_bytes`, `is_available` (BOOL), `approval_status`, `publish_status`, `uploaded_by` (FK), `deleted_at`, timestamps | `INDEX(course_id, is_available, publish_status)` | Manual upload only; access controlled by enrollment + availability. |
| `attendance_records` | `id` (BIGINT PK), `live_class_id` (FK), `course_id` (FK), `student_id` (FK), `status` (`present`, `absent`), `marked_by` (FK -> `users.id`), `marked_at`, `remarks` (VARCHAR 255 NULL), timestamps | `UNIQUE(live_class_id, student_id)`, `INDEX(course_id, student_id)` | Class-based and course-based attendance analytics. |

### 2.6 Payments, Invoices & Refunds (Phase 7)

| Table | Key Columns | Constraints & Indexes | Notes |
| :--- | :--- | :--- | :--- |
| `payments` | `id` (BIGINT PK), `order_number` (VARCHAR 40), `student_id` (FK), `course_id` (FK), `gateway` (`sslcommerz`, `stripe`), `currency` (CHAR 3), `amount` (DECIMAL 10,2), `discount_amount` (DECIMAL 10,2), `status` (`pending`, `processing`, `paid`, `failed`, `cancelled`, `refunded`), `gateway_session_id` (VARCHAR 255 NULL), `gateway_transaction_id` (VARCHAR 255 NULL), `paid_at`, timestamps | `UNIQUE(order_number)`, `UNIQUE(gateway, gateway_transaction_id)`, `INDEX(student_id, status)` | **Never stores card numbers or CVV.** Idempotent gateway verification protects against duplicate callbacks. |
| `payment_transactions` | `id` (BIGINT PK), `payment_id` (FK), `event_type` (`init`, `ipn`, `webhook`, `verify`, `refund`), `gateway_reference`, `gateway_status`, `verified_server_side` (BOOL), `raw_payload_sanitized` (JSON), `created_at` | `INDEX(payment_id, created_at)` | Immutable server-side gateway verification ledger. |
| `invoices` | `id` (BIGINT PK), `payment_id` (FK), `invoice_number` (VARCHAR 40), `student_id` (FK), `course_id` (FK), `subtotal`, `discount`, `total`, `currency`, `pdf_storage_path` (NULL), `issued_at`, timestamps | `UNIQUE(payment_id)`, `UNIQUE(invoice_number)` | Generated once payment is server-side verified as `paid`. |
| `refunds` | `id` (BIGINT PK), `payment_id` (FK), `student_id` (FK), `amount` (DECIMAL 10,2), `reason` (TEXT), `status` (`requested`, `approved`, `rejected`, `processed`, `failed`), `reviewed_by_admin_id` (FK NULL), `admin_note` (TEXT NULL), `gateway_refund_id` (VARCHAR 255 NULL), `requested_at`, `processed_at`, timestamps | `INDEX(payment_id, status)`, `INDEX(student_id, status)` | Admin-approved refund workflow; eligibility rules confirmed before Phase 7. |

### 2.7 Certificates, Reviews, Blog, Notifications & Audit Logs (Phase 8)

| Table | Key Columns | Constraints & Indexes | Notes |
| :--- | :--- | :--- | :--- |
| `certificates` | `id` (BIGINT PK), `certificate_code` (VARCHAR 50), `enrollment_id` (FK), `student_id` (FK), `course_id` (FK), `student_name_snapshot`, `course_title_snapshot`, `issued_at`, `pdf_storage_path`, `revoked_at` (NULL), timestamps | `UNIQUE(certificate_code)`, `UNIQUE(enrollment_id)` | Publicly verifiable by `certificate_code`; completion criteria confirmed before Phase 8. |
| `course_reviews` | `id` (BIGINT PK), `course_id` (FK), `student_id` (FK), `rating` (TINYINT 1..5), `comment` (TEXT), `moderation_status` (`pending`, `approved`, `rejected`, `hidden`), `moderated_by` (FK NULL), `moderated_at`, timestamps | `UNIQUE(course_id, student_id)`, `CHECK(rating BETWEEN 1 AND 5)`, `INDEX(course_id, moderation_status)` | Supports both immediate publish and Admin pre-moderation once clarified. |
| `blog_categories` | `id` (BIGINT PK), `name`, `slug`, timestamps | `UNIQUE(slug)`, `UNIQUE(name)` | CMS taxonomy. |
| `blog_posts` | `id` (BIGINT PK), `category_id` (FK), `author_id` (FK), `title`, `slug`, `excerpt`, `content` (LONGTEXT), `featured_image_path`, `status` (`draft`, `published`, `archived`), `published_at`, timestamps | `UNIQUE(slug)`, `INDEX(status, published_at)` | Admin-managed CMS. |
| `notifications` | `id` (BIGINT PK), `user_id` (FK), `category` (`enrollment`, `payment`, `live_class`, `assignment`, `quiz`, `recording`, `announcement`, `approval`), `title`, `message` (TEXT), `action_url` (NULL), `is_read` (BOOL), `read_at`, `created_at` | `INDEX(user_id, is_read, created_at)` | In-app notification inbox. |
| `audit_logs` | `id` (BIGINT PK), `actor_user_id` (FK NULL), `actor_role`, `action` (VARCHAR 100), `entity_type` (VARCHAR 60), `entity_id` (BIGINT NULL), `before_state` (JSON NULL), `after_state` (JSON NULL), `ip_address`, `user_agent`, `created_at` | `INDEX(entity_type, entity_id)`, `INDEX(actor_user_id, created_at)`, `INDEX(action, created_at)` | Append-only audit trail for logins, role changes, assignments, approvals, refunds, and deletions. |

---

## 3. Open Business Rules Reserved for Confirmation (README Section 13)

Before implementing Phases 5–8, the following configurable rules should be confirmed rather than assumed:
- Exact certificate completion criteria (lessons / quiz pass / assignments)
- Allowed file types and max upload sizes for videos, recordings, materials, and assignments
- Refund eligibility window and conditions
- Whether student reviews require pre-publication Admin approval
- Quiz retake limits, passing marks, and grading rule
