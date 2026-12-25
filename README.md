# Shikhbe Shobai LMS (E-Learning Platform — Team Ctrl Z)

> E-Learning Platform developed by Team Ctrl Z for Web Engineering (CSE 3391, Section A)

- **Status:** Approved requirements baseline
- **Purpose:** Source of truth for backend development and frontend integration.

Read this document before implementing or changing any feature. Do not invent requirements, silently change approved behavior, or redesign the existing frontend.

---

## 1. Project Overview

Shikhbe Shobai LMS is a web-based Learning Management System with three roles: **Admin**, **Instructor**, and **Student**. It supports course and curriculum management, enrollment, video learning, quizzes, assignments, Google Meet class scheduling, manually uploaded recordings, attendance, payments, invoices, refunds, certificates, reviews, blogs, and notifications.

The existing frontend is complete. Backend implementation and integration must preserve its current design, layout, components, responsiveness, and user experience.

---

## 2. Approved Technology Stack

| Layer | Technology |
| :--- | :--- |
| Frontend | Next.js App Router |
| Language | JavaScript (ES6+) only |
| UI | React JSX + Tailwind CSS |
| Backend | Python + FastAPI |
| API | REST API |
| Database | MySQL |
| Payment | SSLCommerz and Stripe |
| Live class | Google Meet |
| Recording | Manual upload |
| Interface language | English only |
| Deployment | VPS / Cloud server |

**Restrictions:** Do not use TypeScript (`.ts` / `.tsx`). Do not replace the approved stack, introduce another payment/live-class provider, or make major architectural changes without approval. Additional backend libraries must have a clear technical purpose.

---

## 3. User Roles and Permissions

### Admin
Admin has full control over the platform. Admin can manage users, instructors, courses, course assignments, all course content, approvals, publishing, enrollments, payments, refunds, quizzes, assignments, live classes, recordings, attendance, certificates, reviews, blogs, notifications, settings, permissions, and audit logs. Admin can create, edit, assign, unassign, publish, unpublish, archive, and delete courses and content.

### Instructor
An Instructor cannot manage any course until Admin explicitly assigns that Instructor to it. After assignment, the Instructor can manage only assigned courses and only within granted permissions. This includes preparing course outlines, curriculum, sections, lessons, learning plans, materials, quizzes, assignments, grading, feedback, student progress, Google Meet schedules, manual recording uploads, attendance, and relevant analytics.

An Instructor cannot assign themselves or others to courses, manage unassigned courses, delete a course, publish content directly to students, manage platform-wide payments/refunds/settings, or bypass server-side authorization. Unassignment revokes further management access but must not delete historical course content or audit records.

### Student
Students can register, verify email, log in, manage their profile, browse published courses, purchase and enroll, access eligible approved content, watch lessons, track progress, attend scheduled classes, view available recordings, take quizzes, submit assignments, view results/feedback/attendance, receive certificates after meeting completion requirements, review eligible courses, download invoices, and receive notifications.

---

## 4. Course Creation and Instructor Assignment

The system must support both workflows below.

### Workflow A — Admin creates the course
1. Admin creates the course and enters its details.
2. Admin may build the complete outline, curriculum, sections, lessons, and other content.
3. Admin may assign one or more Instructors.
4. Assigned Instructors receive access according to permissions granted by Admin.
5. Admin retains full control of the course and all its content.

### Workflow B — Instructor builds the course structure
1. Admin creates a course or course workspace.
2. Admin explicitly assigns an Instructor to it.
3. The assigned course appears in the Instructor dashboard.
4. The Instructor prepares the outline, curriculum, sections, lessons, learning plan, quizzes, assignments, and other permitted content.
5. The Instructor submits new or modified content for Admin review.
6. Students cannot see or access it until Admin approves and publishes it.
7. Admin may edit, approve, reject, unpublish, or remove it at any time.

### Assignment rules
- Assignment is an explicit Admin action; no assignment means no Instructor course-management access.
- An Instructor may be assigned to multiple courses.
- Design the data model to support multiple Instructors per course unless a later approved decision changes this.
- Admin can assign, change, or revoke assignments at any time.
- Revocation must immediately block further Instructor management API actions while preserving course data and history.
- Admin always retains full access.
- Do not give Instructors global course-creation permission. In the Instructor-led workflow, Admin creates the course/workspace and assigns it; the Instructor builds within that assigned workspace.

---

## 5. Mandatory Admin Content Approval Workflow

Admin approval is mandatory before students can see Instructor-created or Instructor-modified course content.

Use clear server-side states such as `draft`, `pending_review`, `approved`, `rejected`, `published`, and `unpublished` (or an equivalent model that preserves the same behavior).

1. Instructor creates or edits content and saves it as Draft or submits it for review.
2. Submitted content enters Pending Review and remains invisible to students.
3. Admin can approve, reject with feedback/reason, edit, remove, publish, or unpublish content.
4. Rejected content remains hidden. Instructor may revise and resubmit it.
5. Approved content becomes visible only when it is published and the student is otherwise authorized to access it.
6. If an Instructor edits previously approved content, the changed version must be reviewed again before the changes become visible.
7. Where practical, preserve the last approved/published version while a replacement is pending review.
8. Record who submitted, reviewed, approved, rejected, edited, published, unpublished, or removed content and when.

A Student may access content only if the Student is enrolled or explicitly authorized, the course is published, the content is approved and published, and the account is permitted to access the platform. Enforce this in backend queries and authorization—not only in the frontend.

---

## 6. Approved Feature List

### Public website and course discovery
- Homepage, About, Contact, Login, Registration
- Course catalog, details, categories, search, and filters
- Course pricing, discounts, curriculum preview, instructor information
- Course reviews and ratings
- Blog listing and details

### Authentication and account management
- Registration, login, logout
- Email verification
- Forgot/reset password
- Secure password hashing
- Profile and profile-picture management
- Password change and account status management
- Role-based access control and protected API endpoints

### Student dashboard
- Enrolled courses and Continue Learning
- Course progress and completed lessons
- Upcoming live classes and recording access
- Assignment submission
- Quiz/examination and results/history
- Attendance history
- Payment history and invoice download
- Course certificates, notifications, profile settings

### Instructor dashboard
- Assigned courses only and course workspace
- Course outline, curriculum, section, and lesson management
- Video and learning-material upload
- Course plan management
- Quiz and assignment creation
- Student list and progress
- Assignment grading and feedback; quiz results
- Google Meet scheduling
- Manual recording upload
- Attendance and course analytics
- Admin review/approval status

### Admin dashboard
- Platform statistics
- Student and Instructor management
- Course creation, assignment, unassignment, and management
- Content review, approval, rejection, editing, removal, and publishing control
- Enrollment, payment, and refund management
- Quiz, assignment, live class, recording, and attendance management
- Certificate management and review moderation
- Blog/CMS, notifications, settings, audit logs, security management

### Course and curriculum management
- Title, description, thumbnail, category, level, duration
- Price, discount price, learning outcomes, requirements
- Course outline, sections, lessons, descriptions
- Video lessons and downloadable materials
- Preview lessons; draft/published states; Admin approval

### Video learning and progress
- Video player and lesson navigation
- Curriculum sidebar
- Lesson completion and progress updates
- Continue watching and last watched lesson
- Course completion percentage
- Restricted course access

### Quiz and examination
- Quiz creation and MCQ questions/options
- Correct-answer configuration
- Duration and timer
- Submission and automatic result calculation
- Marks, percentage, attempt history, performance analytics

### Assignment and grading
- Assignment instructions and deadline
- Maximum marks
- File/link submission
- Instructor review, marks, and feedback
- Submission history and resubmission support

### Live classes
- Google Meet as the approved provider
- Class scheduling by course/instructor
- Date, time, and Meet link
- Upcoming classes and past class history
- Student access to scheduled classes

> **Note:** The approved requirement is scheduling and managing Google Meet links. Do not assume automatic meeting creation or full Google Meet API integration unless separately approved.

### Class recording library
- Manual upload only; automatic recording is not required.
- Admin or authorized assigned Instructor can upload recordings.
- Recording title and description
- Organize by course and associate with class/section/lesson
- Recording library and student access control
- Availability management and authorized deletion

### Attendance
- Class-based attendance
- Present/Absent status
- Student records and attendance history
- Course-based attendance
- Instructor management for assigned courses
- Admin control and attendance analytics

### Payments, invoices, and refunds
- Course checkout and order summary
- SSLCommerz and Stripe integrations
- Server-side payment verification
- Payment status and enrollment activation
- Payment history
- Invoice generation and download
- Refund request, Admin approval, and status tracking

> **Security Rule:** Never treat a frontend success message as proof of payment. Verify transactions server-side with the relevant gateway.

### Certificates
- Automatic certificate generation after course completion
- Student name, course name, completion date
- Unique certificate ID
- PDF download and certificate verification

> **Note:** The exact course-completion criteria (lesson completion, quiz score, assignment completion, etc.) are not yet specified. Do not invent a passing threshold; request confirmation before implementing it.

### Reviews and ratings
- Student reviews and star ratings
- Written feedback and course rating overview
- Admin moderation and review management

### Blog/CMS
- Categories, create/edit/delete posts
- Featured image and post details
- Draft/published status and search

### Notifications
- In-app notifications and read/unread status
- Enrollment and payment confirmation
- Live class reminders
- Assignment deadline and feedback notifications
- Quiz result notifications
- Recording availability and course announcements

### Security and system management
- Secure password hashing and authentication
- Role-based permissions and protected API routes
- Input validation and secure file uploads
- Payment verification
- Audit logs and login/activity tracking
- Rate limiting and CORS configuration
- Environment variables for secrets
- Database backup and consistent error handling

---

## 7. Authorization Matrix

| Action | Admin | Assigned Instructor | Unassigned Instructor | Student |
| :--- | :--- | :--- | :--- | :--- |
| View platform-wide admin data | Yes | No | No | No |
| Create a course | Yes | No | No | No |
| Assign an Instructor | Yes | No | No | No |
| Build course outline | Yes | Assigned course only | No | No |
| Create/edit course content | Yes | Assigned course only | No | No |
| Submit content for review | Not required | Yes | No | No |
| Approve/reject content | Yes | No | No | No |
| Publish/unpublish content | Yes | No, unless separately authorized | No | No |
| Delete a course | Yes | No | No | No |
| Access approved enrolled content | Yes | As authorized | No course access | Yes |
| Manage platform payments/refunds | Yes | No | No | Own records only |
| Manage platform users | Yes | No | No | Own profile only |

---

## 8. Backend and Database Expectations

Design the MySQL schema and FastAPI services around these domain areas:
- Users, roles, profiles, verification/reset tokens
- Courses, categories, course-Instructor assignments
- Sections, lessons, materials, content review/version history
- Enrollments and lesson progress
- Quizzes, questions, options, attempts, and answers
- Assignments, submissions, grades, and feedback
- Live classes and meeting links
- Recordings and attendance
- Payments, transactions, invoices, and refunds
- Certificates, reviews, and ratings
- Blog categories/posts
- Notifications and audit logs

This is a domain checklist, not a requirement to create exactly one table per bullet. Normalize the schema and document relationships, constraints, and indexes before implementation.

### Backend enforcement requirements
- Check course assignment on every Instructor course-management endpoint.
- Check Admin role for assignment, approval, publishing, payment administration, refunds, and global management.
- Check enrollment plus course/content publication and approval before returning Student content.
- Use database transactions for sensitive operations such as payment state changes and enrollment activation.
- Keep audit trails for sensitive administrative actions.
- Never rely only on frontend route guards or hidden buttons.

---

## 9. Frontend Preservation and Integration Rules

- Preserve the existing Next.js UI, layout, colors, typography, components, and responsive behavior.
- Do not create a replacement frontend or redesign completed pages.
- Do not remove existing features or UI elements without approval.
- Integrate APIs into the existing project structure.
- Use JavaScript/JSX only; no TypeScript.
- Keep API configuration and secrets in environment variables.
- Add loading, empty, success, and error states without disrupting the approved design.
- Make only the smallest necessary UI changes for approved functionality and explain them.

---

## 10. Team and Work Allocation

| Member | GitHub Username | Responsibility |
| :--- | :--- | :--- |
| Amir Hamza | `amirhamzaa` | Frontend / Team Lead |
| Masud Rana | `masudrasel56` | Backend |
| Gopi Kanto Roy | `Gopy-bit` | Integration / QA |

Coordinate API contracts and database models before parallel implementation. Use pull requests and review changes before merging into the main branch.

---

## 11. Suggested Development Phases

1. Requirements confirmation and architecture
2. MySQL schema and relationship design
3. FastAPI foundation and configuration
4. Authentication, email verification, and RBAC
5. Course management and Instructor assignment
6. Content submission, review, approval, and publishing
7. Enrollment and Student access control
8. Video learning and progress tracking
9. Quiz and examination
10. Assignment submission and grading
11. Google Meet class scheduling
12. Manual recording upload and library
13. Attendance management
14. SSLCommerz and Stripe payments
15. Invoice and refund management
16. Certificate generation
17. Reviews and ratings
18. Blog and CMS
19. Notifications
20. Dashboard API integration
21. Testing, security review, deployment, and documentation

---

## 12. Critical Acceptance Tests

### Roles and assignment
- An unassigned Instructor cannot access course-management APIs.
- An assigned Instructor can manage only assigned course(s).
- An Instructor cannot assign themselves or another Instructor.
- Unassignment revokes management access immediately.
- Admin can manage every course and its content.

### Approval workflow
- Instructor-submitted content is invisible to Students before Admin approval and publication.
- Rejected content remains hidden.
- Admin can approve, reject, edit, unpublish, and remove content.
- Instructor edits to approved content require review before the changed version is visible.
- Students cannot retrieve hidden content by guessing API URLs or IDs.
- Approval/rejection actions are recorded in audit logs.

### Student access
- Students cannot access a course without enrollment or explicit authorization.
- Students cannot access unpublished courses.
- Students cannot access pending, rejected, or unpublished content.
- Students can access eligible approved and published content.

### Payments and general security
- Enrollment is not activated from a client-side success response alone.
- SSLCommerz and Stripe states are verified server-side.
- Duplicate gateway callbacks do not create duplicate enrollments or transactions.
- Refund status is tracked accurately.
- Authentication and authorization are tested at API level.
- Uploads are validated and access-controlled.
- Secrets are not committed to Git.
- Backup and deployment procedures are documented.

---

## 13. Requirements Requiring Clarification Before Implementation

Do not guess the following:
1. Exact course-completion criteria for automatic certificates.
2. Whether multiple Instructors per course should be enabled in the user interface (the suggested data model supports it).
3. Whether Google Meet links are entered manually or meetings are created through a Google integration.
4. Allowed file types and maximum upload sizes for lessons, assignments, and recordings.
5. Refund eligibility rules and time limits.
6. Whether reviews require Admin approval before publication.
7. Quiz retake limits, passing marks, and grading rules.
8. Whether attendance is entered manually or integrated with another service.
9. Email delivery provider and notification channels beyond in-app notifications.
10. VPS/cloud provider, operating system, domain, and production infrastructure details.

---

## 14. Instructions for Integravity / AI Coding Agent

### Before changing code
1. Read this entire README.
2. Inspect the existing repository and implementation.
3. Identify existing pages, components, routes, and features before assuming something is missing.
4. Prepare a concise implementation plan and list the files that need changes.
5. Report conflicts between existing code and this requirements document.
6. Ask for clarification when a requirement is unresolved or contradictory.
7. Do not invent business rules, change the stack, or add unapproved features.

### During implementation
- Preserve the existing frontend and design.
- Use JavaScript/JSX only; never introduce TypeScript.
- Enforce authorization on the server for every protected operation.
- Enforce Instructor assignment and Admin approval in backend services and APIs.
- Restrict Student visibility to approved and published content.
- Implement only the requested task or phase; do not rewrite unrelated modules.
- Avoid unnecessary dependencies and broad refactors.
- Do not claim a feature is complete unless it has been implemented and tested.
- Report changed files, API endpoints, database changes, tests run, and remaining issues.

If implementation details are not specified here, stop and ask rather than guessing.

---

## Running the Application Locally (Windows)

To start both servers with a single click without PowerShell `.ps1` restriction issues:
1. Double-click `run_dev.bat` in the project root, or
2. Run dedicated batch files:
   - `run_backend.bat` (FastAPI backend on `0.0.0.0:8000`)
   - `run_frontend.bat` (Next.js frontend on `0.0.0.0:8080`)

Manual PowerShell / Command Prompt commands:
- **Backend**: `cd backend; .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload`
- **Frontend**: `node --run start -- -H 0.0.0.0 -p 8080`

## Running the Application Locally (Windows)

To start both servers with a single click without PowerShell `.ps1` restriction issues:
1. Double-click `run_dev.bat` in the project root, or
2. Run dedicated batch files:
   - `run_backend.bat` (FastAPI backend on `0.0.0.0:8000`)
   - `run_frontend.bat` (Next.js frontend on `0.0.0.0:8080`)

Manual PowerShell / Command Prompt commands:
- **Backend**: `cd backend; .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload`
- **Frontend**: `node --run start -- -H 0.0.0.0 -p 8080`
