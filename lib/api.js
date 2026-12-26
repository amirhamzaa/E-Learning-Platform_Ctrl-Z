/**
 * API client and authentication token management for Shikhbe Shobai LMS.
 * Communicates with FastAPI backend at /api/v1.
 */

export function getApiBaseUrl() {
  if (typeof window !== "undefined") {
    // Client-side: use relative path to route through Next.js proxy rewrite
    // This eliminates CORS, browser Private Network Access blocks, and IP binding mismatches
    return "/api/v1";
  }
  return process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1";
}

const STORAGE_KEYS = {
  ACCESS_TOKEN: "ss_access_token",
  REFRESH_TOKEN: "ss_refresh_token",
  USER: "ss_current_user",
  PENDING_EMAIL: "ss_pending_email",
};

/**
 * Access token getter (client-side only).
 */
export function getAccessToken() {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(STORAGE_KEYS.ACCESS_TOKEN);
}

/**
 * Refresh token getter (client-side only).
 */
export function getRefreshToken() {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(STORAGE_KEYS.REFRESH_TOKEN);
}

/**
 * Cached user profile getter.
 */
export function getCurrentUser() {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem(STORAGE_KEYS.USER);
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

/**
 * Store session tokens and user state in localStorage.
 */
export function setAuthSession({ accessToken, refreshToken, user }) {
  if (typeof window === "undefined") return;
  if (accessToken) {
    localStorage.setItem(STORAGE_KEYS.ACCESS_TOKEN, accessToken);
  }
  if (refreshToken) {
    localStorage.setItem(STORAGE_KEYS.REFRESH_TOKEN, refreshToken);
  }
  if (user) {
    localStorage.setItem(STORAGE_KEYS.USER, JSON.stringify(user));
  }
}

/**
 * Clear stored credentials on logout.
 */
export function clearAuthSession() {
  if (typeof window === "undefined") return;
  localStorage.removeItem(STORAGE_KEYS.ACCESS_TOKEN);
  localStorage.removeItem(STORAGE_KEYS.REFRESH_TOKEN);
  localStorage.removeItem(STORAGE_KEYS.USER);
}

/**
 * Central API fetch wrapper with JSON envelope handling, cookies, and bearer auth.
 */
export async function apiFetch(endpoint, options = {}) {
  const baseUrl = getApiBaseUrl();
  const url = endpoint.startsWith("http")
    ? endpoint
    : `${baseUrl}${endpoint.startsWith("/") ? "" : "/"}${endpoint}`;

  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };

  const token = getAccessToken();
  if (token && !headers.Authorization) {
    headers.Authorization = `Bearer ${token}`;
  }

  const config = {
    ...options,
    headers,
    credentials: "include", // Enables HttpOnly refresh_token cookie
  };

  let response;
  try {
    response = await fetch(url, config);
  } catch (netErr) {
    throw new Error(
      "Unable to connect to LMS backend server. Please verify the API is running on port 8000."
    );
  }

  // Handle 401 Token Refresh automatically if refresh token exists
  if (
    response.status === 401 &&
    !endpoint.includes("/auth/login") &&
    !endpoint.includes("/auth/refresh")
  ) {
    const rawRefresh = getRefreshToken();
    if (rawRefresh) {
      try {
        const refreshRes = await fetch(`${baseUrl}/auth/refresh`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "include",
          body: JSON.stringify({ refresh_token: rawRefresh }),
        });
        if (refreshRes.ok) {
          const freshTokens = await refreshRes.json();
          setAuthSession({
            accessToken: freshTokens.access_token,
            refreshToken: freshTokens.refresh_token,
            user: freshTokens.user,
          });
          // Retry original request with new access token
          headers.Authorization = `Bearer ${freshTokens.access_token}`;
          return fetch(url, { ...config, headers });
        } else {
          clearAuthSession();
        }
      } catch {
        clearAuthSession();
      }
    }
  }

  const contentType = response.headers.get("content-type");
  let data = null;
  if (contentType && contentType.includes("application/json")) {
    data = await response.json();
  } else {
    data = await response.text();
  }

  if (!response.ok) {
    let errorMessage = "";
    if (typeof data === "object" && data !== null) {
      if (Array.isArray(data.error?.details) && data.error.details.length > 0) {
        errorMessage = data.error.details
          .map((item) => {
            const rawMsg = (item?.message || "Invalid value").replace(/^Value error,\s*/i, "");
            const field = item?.field ? item.field.replace(/^body\./, "") : "";
            return field ? `${field}: ${rawMsg}` : rawMsg;
          })
          .join(" | ");
      } else {
        errorMessage = data.error?.message || data.detail || data.message;
      }
    } else {
      errorMessage = data;
    }
    const error = new Error(
      errorMessage || `HTTP request failed with status ${response.status}`
    );
    error.status = response.status;
    error.data = data;
    throw error;
  }

  return data;
}

// ============================================================================
// Authentication API Endpoints
// ============================================================================

/**
 * Log in with email/password credentials.
 */
export async function loginUser(email, password) {
  const data = await apiFetch("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
  setAuthSession({
    accessToken: data.access_token,
    refreshToken: data.refresh_token,
    user: data.user,
  });
  return data;
}

/**
 * Register a new student.
 */
export async function registerStudent(payload) {
  return apiFetch("/auth/register", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

/**
 * Verify account using 6-digit email OTP.
 */
export async function verifyEmailCode(email, code) {
  return apiFetch("/auth/verify-email", {
    method: "POST",
    body: JSON.stringify({ email, code }),
  });
}

/**
 * Resend a fresh 6-digit email verification code.
 */
export async function resendVerificationCode(email) {
  return apiFetch("/auth/resend-verification", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

/**
 * Request password reset instructions via 6-digit OTP.
 */
export async function forgotPassword(email) {
  return apiFetch("/auth/forgot-password", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

/**
 * Reset account password with 6-digit OTP.
 */
export async function resetPassword(email, code, newPassword, confirmPassword) {
  return apiFetch("/auth/reset-password", {
    method: "POST",
    body: JSON.stringify({
      email,
      code,
      new_password: newPassword,
      confirm_password: confirmPassword,
    }),
  });
}

/**
 * Change authenticated user password.
 */
export async function changePassword(currentPassword, newPassword, confirmPassword) {
  return apiFetch("/auth/change-password", {
    method: "POST",
    body: JSON.stringify({
      current_password: currentPassword,
      new_password: newPassword,
      confirm_password: confirmPassword,
    }),
  });
}

/**
 * Revoke current session on server and clear local tokens.
 */
export async function logoutUser() {
  const rawRefresh = getRefreshToken();
  try {
    await apiFetch("/auth/logout", {
      method: "POST",
      body: JSON.stringify({ refresh_token: rawRefresh }),
    });
  } catch {
    // Graceful logout even if backend unreachable
  } finally {
    clearAuthSession();
  }
}

/**
 * Fetch authenticated caller's profile.
 */
export async function fetchMyProfile() {
  return apiFetch("/users/me", { method: "GET" });
}

/**
 * Update authenticated caller's profile.
 */
export async function updateMyProfile(profileData) {
  return apiFetch("/users/me", {
    method: "PATCH",
    body: JSON.stringify(profileData),
  });
}

// ============================================================================
// Course & Curriculum API Endpoints (Phase 3)
// ============================================================================

/**
 * Fetch published courses catalog with filters.
 */
export async function fetchCourses(params = {}) {
  const query = new URLSearchParams();
  if (params.category && params.category !== "all") query.append("category", params.category);
  if (params.level && params.level !== "All Levels") query.append("level", params.level);
  if (params.search) query.append("search", params.search);
  if (params.page) query.append("page", params.page);
  if (params.page_size) query.append("page_size", params.page_size);

  const qs = query.toString();
  return apiFetch(`/courses${qs ? `?${qs}` : ""}`, { method: "GET" });
}

/**
 * Fetch active categories for catalog filtering.
 */
export async function fetchCourseCategories() {
  return apiFetch("/courses/categories", { method: "GET" });
}

/**
 * Fetch complete public details of a published course by slug.
 */
export async function fetchCourseDetails(slug) {
  return apiFetch(`/courses/${slug}`, { method: "GET" });
}

// ============================================================================
// Instructor Workspace & Curriculum Endpoints
// ============================================================================

/**
 * Fetch courses explicitly assigned to the calling instructor.
 */
export async function fetchInstructorCourses(params = {}) {
  const query = new URLSearchParams();
  if (params.search) query.append("search", params.search);
  if (params.page) query.append("page", params.page);
  if (params.page_size) query.append("page_size", params.page_size);

  const qs = query.toString();
  return apiFetch(`/instructor/courses${qs ? `?${qs}` : ""}`, { method: "GET" });
}

/**
 * Fetch assigned course details with full curriculum for instructor.
 */
export async function fetchInstructorCourseDetails(courseId) {
  return apiFetch(`/instructor/courses/${courseId}`, { method: "GET" });
}

/**
 * Create a new section in an assigned course.
 */
export async function createCourseSection(courseId, sectionData) {
  return apiFetch(`/instructor/courses/${courseId}/sections`, {
    method: "POST",
    body: JSON.stringify(sectionData),
  });
}

/**
 * Update section title/description/ordering.
 */
export async function updateCourseSection(sectionId, sectionData) {
  return apiFetch(`/instructor/sections/${sectionId}`, {
    method: "PUT",
    body: JSON.stringify(sectionData),
  });
}

/**
 * Delete a curriculum section.
 */
export async function deleteCourseSection(sectionId) {
  return apiFetch(`/instructor/sections/${sectionId}`, { method: "DELETE" });
}

/**
 * Reorder sections in a course.
 */
export async function reorderCourseSections(courseId, items) {
  return apiFetch(`/instructor/courses/${courseId}/sections/reorder`, {
    method: "POST",
    body: JSON.stringify({ items }),
  });
}

/**
 * Submit section for admin moderation review.
 */
export async function submitCourseSection(sectionId, notes = "") {
  return apiFetch(`/instructor/sections/${sectionId}/submit`, {
    method: "POST",
    body: JSON.stringify({ notes }),
  });
}

/**
 * Create a new lesson inside an authorized section.
 */
export async function createCourseLesson(courseId, sectionId, lessonData) {
  return apiFetch(`/instructor/courses/${courseId}/sections/${sectionId}/lessons`, {
    method: "POST",
    body: JSON.stringify(lessonData),
  });
}

/**
 * Update lesson content (version-isolated if live & approved).
 */
export async function updateCourseLesson(lessonId, lessonData) {
  return apiFetch(`/instructor/lessons/${lessonId}`, {
    method: "PUT",
    body: JSON.stringify(lessonData),
  });
}

/**
 * Soft-delete a lesson.
 */
export async function deleteCourseLesson(lessonId) {
  return apiFetch(`/instructor/lessons/${lessonId}`, { method: "DELETE" });
}

/**
 * Reorder lessons within a section.
 */
export async function reorderCourseLessons(sectionId, courseId, items) {
  return apiFetch(`/instructor/sections/${sectionId}/lessons/reorder?course_id=${courseId}`, {
    method: "POST",
    body: JSON.stringify({ items }),
  });
}

/**
 * Submit lesson draft for admin approval.
 */
export async function submitCourseLesson(lessonId, notes = "") {
  return apiFetch(`/instructor/lessons/${lessonId}/submit`, {
    method: "POST",
    body: JSON.stringify({ notes }),
  });
}

/**
 * Fetch calling instructor's moderation submissions and feedback.
 */
export async function fetchInstructorRevisions(params = {}) {
  const query = new URLSearchParams();
  if (params.status) query.append("status", params.status);
  if (params.page) query.append("page", params.page);
  if (params.page_size) query.append("page_size", params.page_size);

  const qs = query.toString();
  return apiFetch(`/instructor/revisions${qs ? `?${qs}` : ""}`, { method: "GET" });
}

// ============================================================================
// Admin Course & Content Review Endpoints
// ============================================================================

/**
 * Fetch all categories for admin.
 */
export async function fetchAdminCategories() {
  return apiFetch("/admin/categories", { method: "GET" });
}

/**
 * Create new category (Admin).
 */
export async function createAdminCategory(categoryData) {
  return apiFetch("/admin/categories", {
    method: "POST",
    body: JSON.stringify(categoryData),
  });
}

/**
 * Update existing category (Admin).
 */
export async function updateAdminCategory(categoryId, categoryData) {
  return apiFetch(`/admin/categories/${categoryId}`, {
    method: "PUT",
    body: JSON.stringify(categoryData),
  });
}

/**
 * Delete unused category (Admin).
 */
export async function deleteAdminCategory(categoryId) {
  return apiFetch(`/admin/categories/${categoryId}`, { method: "DELETE" });
}

/**
 * List all courses with admin filters.
 */
export async function fetchAdminCourses(params = {}) {
  const query = new URLSearchParams();
  if (params.categoryId) query.append("category_id", params.categoryId);
  if (params.publishStatus) query.append("publish_status", params.publishStatus);
  if (params.approvalStatus) query.append("approval_status", params.approvalStatus);
  if (params.search) query.append("search", params.search);
  if (params.page) query.append("page", params.page);
  if (params.page_size) query.append("page_size", params.page_size);

  const qs = query.toString();
  return apiFetch(`/admin/courses${qs ? `?${qs}` : ""}`, { method: "GET" });
}

/**
 * Create official course (Admin).
 */
export async function createAdminCourse(courseData) {
  return apiFetch("/admin/courses", {
    method: "POST",
    body: JSON.stringify(courseData),
  });
}

/**
 * Get full course details with curriculum and assigned instructors (Admin).
 */
export async function fetchAdminCourseDetails(courseId) {
  return apiFetch(`/admin/courses/${courseId}`, { method: "GET" });
}

/**
 * Update course metadata (Admin).
 */
export async function updateAdminCourse(courseId, courseData) {
  return apiFetch(`/admin/courses/${courseId}`, {
    method: "PUT",
    body: JSON.stringify(courseData),
  });
}

/**
 * Soft delete course (Admin).
 */
export async function deleteAdminCourse(courseId) {
  return apiFetch(`/admin/courses/${courseId}`, { method: "DELETE" });
}

/**
 * Publish course to public catalog (Admin).
 */
export async function publishAdminCourse(courseId) {
  return apiFetch(`/admin/courses/${courseId}/publish`, { method: "POST" });
}

/**
 * Approve and publish a pending instructor course (Admin).
 */
export async function approveAdminCourse(courseId) {
  return apiFetch(`/admin/courses/${courseId}/approve`, { method: "POST" });
}

/**
 * Reject a pending instructor course (Admin).
 */
export async function rejectAdminCourse(courseId) {
  return apiFetch(`/admin/courses/${courseId}/reject`, { method: "POST" });
}

/**
 * List platform users for Admin role management.
 */
export async function fetchAdminUsers(params = {}) {
  const query = new URLSearchParams();
  if (params.role) query.append("role", params.role);
  if (params.page) query.append("page", params.page);
  if (params.page_size) query.append("page_size", params.page_size);
  const qs = query.toString();
  return apiFetch(`/admin/users${qs ? `?${qs}` : ""}`, { method: "GET" });
}

/**
 * Fetch complete profile, courses, enrollments, payments, refunds, and logs for a user (Admin only).
 */
export async function fetchAdminUserDetails(userId) {
  return apiFetch(`/admin/users/${userId}/details`, { method: "GET" });
}

/**
 * Update a user's role between 'student' and 'instructor' (Admin only).
 */
export async function updateAdminUserRole(userId, role) {
  return apiFetch(`/admin/users/${userId}/role`, {
    method: "PATCH",
    body: JSON.stringify({ role }),
  });
}

/**
 * Restrict (suspend) or unrestrict (activate) any user or instructor (Admin only).
 */
export async function updateAdminUserStatus(userId, status, reason = "") {
  return apiFetch(`/admin/users/${userId}/status`, {
    method: "PATCH",
    body: JSON.stringify({ status, reason }),
  });
}

/**
 * Search user activity and security audit logs (Admin only).
 */
export async function fetchAdminAuditLogs({
  search,
  entity_type,
  action,
  actorId,
  actor_id,
  limit = 50,
  page = 1,
} = {}) {
  const query = new URLSearchParams({ page: String(page), limit: String(limit) });
  if (search) query.append("search", search);
  if (entity_type) query.append("entity_type", entity_type);
  if (action) query.append("action", action);
  const resolvedActorId = actorId ?? actor_id;
  if (resolvedActorId) query.append("actor_id", String(resolvedActorId));
  return apiFetch(`/admin/audit-logs?${query.toString()}`, { method: "GET" });
}

/**
 * Add a lesson directly to any course (Admin only).
 */
export async function addAdminCourseLesson(courseId, lessonData) {
  return apiFetch(`/admin/courses/${courseId}/lessons`, {
    method: "POST",
    body: JSON.stringify(lessonData),
  });
}

/**
 * Soft-delete any lesson from any course (Admin only).
 */
export async function deleteAdminLesson(lessonId) {
  return apiFetch(`/admin/lessons/${lessonId}`, { method: "DELETE" });
}

/**
 * Create a new course as an Instructor (submitted as pending_review).
 */
export async function createInstructorCourse(courseData) {
  return apiFetch("/instructor/courses", {
    method: "POST",
    body: JSON.stringify(courseData),
  });
}

/**
 * Unpublish course (Admin).
 */
export async function unpublishAdminCourse(courseId) {
  return apiFetch(`/admin/courses/${courseId}/unpublish`, { method: "POST" });
}

/**
 * Archive course (Admin).
 */
export async function archiveAdminCourse(courseId) {
  return apiFetch(`/admin/courses/${courseId}/archive`, { method: "POST" });
}

/**
 * Restore course from archive (Admin).
 */
export async function restoreAdminCourse(courseId) {
  return apiFetch(`/admin/courses/${courseId}/restore`, { method: "POST" });
}

/**
 * Assign instructor to course (Admin).
 */
export async function assignCourseInstructor(courseId, assignData) {
  return apiFetch(`/admin/courses/${courseId}/instructors`, {
    method: "POST",
    body: JSON.stringify(assignData),
  });
}

/**
 * Revoke instructor access from course (Admin).
 */
export async function revokeCourseInstructor(courseId, instructorId) {
  return apiFetch(`/admin/courses/${courseId}/instructors/${instructorId}`, {
    method: "DELETE",
  });
}

/**
 * Fetch moderation review queue (Admin).
 */
export async function fetchAdminReviewQueue(params = {}) {
  const query = new URLSearchParams();
  if (params.status) query.append("status", params.status);
  if (params.entityType) query.append("entity_type", params.entityType);
  if (params.courseId) query.append("course_id", params.courseId);
  if (params.page) query.append("page", params.page);
  if (params.page_size) query.append("page_size", params.page_size);

  const qs = query.toString();
  return apiFetch(`/admin/content-reviews${qs ? `?${qs}` : ""}`, { method: "GET" });
}

/**
 * Review content submission: approve or reject with mandatory feedback (Admin).
 */
export async function reviewContentSubmission(revisionId, reviewData) {
  return apiFetch(`/admin/content-reviews/${revisionId}`, {
    method: "POST",
    body: JSON.stringify(reviewData),
  });
}

// ============================================================================
// Phase 4: Student Enrollment, Video Learning & Progress Tracking
// ============================================================================

/**
 * Self-enroll in a free course.
 */
export async function enrollStudentInCourse(courseId) {
  return apiFetch(`/student/enroll/${courseId}`, {
    method: "POST",
  });
}

/**
 * Fetch the logged-in student's active enrollments with progress.
 */
export async function fetchStudentEnrollments(params = {}) {
  const query = new URLSearchParams();
  if (params.page) query.append("page", params.page);
  if (params.page_size) query.append("page_size", params.page_size);

  const qs = query.toString();
  return apiFetch(`/student/enrollments${qs ? `?${qs}` : ""}`, {
    method: "GET",
  });
}

/**
 * Check student enrollment status for a specific course.
 */
export async function fetchCourseEnrollmentStatus(courseId) {
  return apiFetch(`/student/courses/${courseId}/status`, {
    method: "GET",
  });
}

/**
 * Get authenticated classroom view with video URLs and progress state.
 */
export async function fetchClassroomView(courseSlug) {
  return apiFetch(`/learning/courses/${courseSlug}/classroom`, {
    method: "GET",
  });
}

/**
 * Send playback heartbeat / seek progress update for a lesson.
 */
export async function updatePlaybackProgress({ lessonId, watchedSeconds }) {
  return apiFetch("/learning/progress", {
    method: "POST",
    body: JSON.stringify({
      lesson_id: lessonId,
      watched_seconds: watchedSeconds,
    }),
  });
}

/**
 * Toggle lesson completion status and recalculate course progress.
 */
export async function toggleLessonCompletion(lessonId, isCompleted = true) {
  return apiFetch(`/learning/lessons/${lessonId}/complete`, {
    method: "POST",
    body: JSON.stringify({
      is_completed: isCompleted,
    }),
  });
}

/**
 * Fetch downloadable materials for a lesson.
 */
export async function fetchLessonMaterials(lessonId) {
  return apiFetch(`/learning/lessons/${lessonId}/materials`, {
    method: "GET",
  });
}

/**
 * Attach downloadable material to a lesson (Admin / Instructor).
 */
export async function createLessonMaterial(lessonId, materialData) {
  return apiFetch(`/learning/lessons/${lessonId}/materials`, {
    method: "POST",
    body: JSON.stringify(materialData),
  });
}

/**
 * List enrollments with filters (Admin only).
 */
export async function fetchAdminEnrollments(params = {}) {
  const query = new URLSearchParams();
  if (params.courseId) query.append("course_id", params.courseId);
  if (params.studentId) query.append("student_id", params.studentId);
  if (params.status) query.append("status", params.status);
  if (params.search) query.append("search", params.search);
  if (params.page) query.append("page", params.page);
  if (params.page_size) query.append("page_size", params.page_size);

  const qs = query.toString();
  return apiFetch(`/admin/enrollments${qs ? `?${qs}` : ""}`, {
    method: "GET",
  });
}

/**
 * Grant manual enrollment to a student (Admin only).
 */
export async function grantAdminEnrollment(grantData) {
  return apiFetch("/admin/enrollments", {
    method: "POST",
    body: JSON.stringify(grantData),
  });
}

/**
 * Update enrollment status (e.g. revoke or restore) (Admin only).
 */
export async function updateAdminEnrollmentStatus(enrollmentId, statusData) {
  return apiFetch(`/admin/enrollments/${enrollmentId}/status`, {
    method: "PATCH",
    body: JSON.stringify(statusData),
  });
}

// ============================================================================
// Phase 5: Quizzes & MCQ Assessments API Client
// ============================================================================

/**
 * Fetch available quizzes for an enrolled student.
 */
export async function fetchStudentCourseQuizzes(slug) {
  return apiFetch(`/courses/${slug}/quizzes`, {
    method: "GET",
  });
}

/**
 * Start a timed quiz session for an enrolled student.
 */
export async function startQuizAttempt(quizId) {
  return apiFetch(`/quizzes/${quizId}/start`, {
    method: "POST",
  });
}

/**
 * Save an answer during an in-progress quiz session.
 */
export async function submitQuizAnswer(attemptId, answerData) {
  return apiFetch(`/attempts/${attemptId}/answer`, {
    method: "POST",
    body: JSON.stringify(answerData),
  });
}

/**
 * Submit exam for automatic evaluation and scoring.
 */
export async function submitQuizAttempt(attemptId, submitData = {}) {
  return apiFetch(`/attempts/${attemptId}/submit`, {
    method: "POST",
    body: JSON.stringify(submitData),
  });
}

/**
 * Fetch quiz examination scorecard and question explanations.
 */
export async function fetchQuizResult(attemptId) {
  return apiFetch(`/attempts/${attemptId}/result`, {
    method: "GET",
  });
}

// ============================================================================
// Phase 5: Practical Assignments API Client
// ============================================================================

/**
 * Fetch course assignments and student submission history.
 */
export async function fetchStudentCourseAssignments(slug) {
  return apiFetch(`/courses/${slug}/assignments`, {
    method: "GET",
  });
}

/**
 * Submit practical deliverable links and notes.
 */
export async function submitStudentAssignment(assignmentId, submissionData) {
  return apiFetch(`/assignments/${assignmentId}/submit`, {
    method: "POST",
    body: JSON.stringify(submissionData),
  });
}

// ============================================================================
// Phase 5: Instructor & Admin Assessment Workspace API Client
// ============================================================================

/**
 * Create a new course quiz (Instructor / Admin).
 */
export async function createInstructorQuiz(courseId, quizData) {
  return apiFetch(`/instructor/courses/${courseId}/quizzes`, {
    method: "POST",
    body: JSON.stringify(quizData),
  });
}

/**
 * List all quizzes in course workspace (Instructor / Admin).
 */
export async function fetchInstructorCourseQuizzes(courseId) {
  return apiFetch(`/instructor/courses/${courseId}/quizzes`, {
    method: "GET",
  });
}

/**
 * Get quiz details with questions for editing (Instructor / Admin).
 */
export async function fetchInstructorQuizDetail(quizId) {
  return apiFetch(`/instructor/quizzes/${quizId}`, {
    method: "GET",
  });
}

/**
 * Update quiz metadata or publish status (Instructor / Admin).
 */
export async function updateInstructorQuiz(quizId, updateData) {
  return apiFetch(`/instructor/quizzes/${quizId}`, {
    method: "PUT",
    body: JSON.stringify(updateData),
  });
}

/**
 * Delete a quiz (Instructor / Admin).
 */
export async function deleteInstructorQuiz(quizId) {
  return apiFetch(`/instructor/quizzes/${quizId}`, {
    method: "DELETE",
  });
}

/**
 * Add a question with options to a quiz (Instructor / Admin).
 */
export async function addInstructorQuizQuestion(quizId, questionData) {
  return apiFetch(`/instructor/quizzes/${quizId}/questions`, {
    method: "POST",
    body: JSON.stringify(questionData),
  });
}

/**
 * Update a question in a quiz (Instructor / Admin).
 */
export async function updateInstructorQuizQuestion(questionId, questionData) {
  return apiFetch(`/instructor/questions/${questionId}`, {
    method: "PUT",
    body: JSON.stringify(questionData),
  });
}

/**
 * Delete a question from a quiz (Instructor / Admin).
 */
export async function deleteInstructorQuizQuestion(questionId) {
  return apiFetch(`/instructor/questions/${questionId}`, {
    method: "DELETE",
  });
}

/**
 * Create a practical assignment (Instructor / Admin).
 */
export async function createInstructorAssignment(courseId, assignmentData) {
  return apiFetch(`/instructor/courses/${courseId}/assignments`, {
    method: "POST",
    body: JSON.stringify(assignmentData),
  });
}

/**
 * List course assignments in workspace (Instructor / Admin).
 */
export async function fetchInstructorCourseAssignments(courseId) {
  return apiFetch(`/instructor/courses/${courseId}/assignments`, {
    method: "GET",
  });
}

/**
 * Update an assignment (Instructor / Admin).
 */
export async function updateInstructorAssignment(assignmentId, updateData) {
  return apiFetch(`/instructor/assignments/${assignmentId}`, {
    method: "PUT",
    body: JSON.stringify(updateData),
  });
}

/**
 * Delete an assignment (Instructor / Admin).
 */
export async function deleteInstructorAssignment(assignmentId) {
  return apiFetch(`/instructor/assignments/${assignmentId}`, {
    method: "DELETE",
  });
}

/**
 * List student submissions for an assignment (Instructor / Admin).
 */
export async function fetchAssignmentSubmissions(assignmentId) {
  return apiFetch(`/instructor/assignments/${assignmentId}/submissions`, {
    method: "GET",
  });
}

/**
 * Grade a student submission (Instructor / Admin).
 */
export async function gradeAssignmentSubmission(submissionId, gradeData) {
  return apiFetch(`/instructor/submissions/${submissionId}/grade`, {
    method: "POST",
    body: JSON.stringify(gradeData),
  });
}

// ============================================================================
// Phase 6: Live Classes, Attendance & Class Recordings API Client
// ============================================================================

/**
 * Fetch scheduled & live classes for an enrolled student.
 */
export async function fetchStudentCourseLiveClasses(slug) {
  return apiFetch(`/courses/${slug}/live-classes`, {
    method: "GET",
  });
}

/**
 * Join a live class session and record attendance.
 */
export async function joinLiveClass(liveClassId) {
  return apiFetch(`/live-classes/${liveClassId}/join`, {
    method: "POST",
  });
}

/**
 * Fetch archived class recordings for an enrolled student.
 */
export async function fetchStudentCourseRecordings(slug) {
  return apiFetch(`/courses/${slug}/recordings`, {
    method: "GET",
  });
}

/**
 * Fetch personal attendance rate, counts, and session log.
 */
export async function fetchStudentAttendanceSummary(slug) {
  return apiFetch(`/courses/${slug}/my-attendance`, {
    method: "GET",
  });
}

/**
 * Schedule a new live class (Instructor / Admin).
 */
export async function createInstructorLiveClass(courseId, liveClassData) {
  return apiFetch(`/instructor/courses/${courseId}/live-classes`, {
    method: "POST",
    body: JSON.stringify(liveClassData),
  });
}

/**
 * List all live classes in course workspace (Instructor / Admin).
 */
export async function fetchInstructorCourseLiveClasses(courseId) {
  return apiFetch(`/instructor/courses/${courseId}/live-classes`, {
    method: "GET",
  });
}

/**
 * Update live class details or status (Instructor / Admin).
 */
export async function updateInstructorLiveClass(liveClassId, updateData) {
  return apiFetch(`/instructor/live-classes/${liveClassId}`, {
    method: "PUT",
    body: JSON.stringify(updateData),
  });
}

/**
 * Cancel and soft-delete a live class (Instructor / Admin).
 */
export async function deleteInstructorLiveClass(liveClassId) {
  return apiFetch(`/instructor/live-classes/${liveClassId}`, {
    method: "DELETE",
  });
}

/**
 * Get attendance roster for a live class (Instructor / Admin).
 */
export async function fetchClassAttendanceRoster(liveClassId) {
  return apiFetch(`/instructor/live-classes/${liveClassId}/attendance`, {
    method: "GET",
  });
}

/**
 * Batch mark student attendance for a class (Instructor / Admin).
 */
export async function markBatchClassAttendance(liveClassId, attendanceData) {
  return apiFetch(`/instructor/live-classes/${liveClassId}/attendance`, {
    method: "POST",
    body: JSON.stringify(attendanceData),
  });
}

/**
 * Upload / link a class recording (Instructor / Admin).
 */
export async function createInstructorClassRecording(courseId, recordingData) {
  return apiFetch(`/instructor/courses/${courseId}/recordings`, {
    method: "POST",
    body: JSON.stringify(recordingData),
  });
}

/**
 * List class recordings in course workspace (Instructor / Admin).
 */
export async function fetchInstructorCourseRecordings(courseId) {
  return apiFetch(`/instructor/courses/${courseId}/recordings`, {
    method: "GET",
  });
}

/**
 * Update class recording metadata or availability (Instructor / Admin).
 */
export async function updateInstructorClassRecording(recordingId, updateData) {
  return apiFetch(`/instructor/recordings/${recordingId}`, {
    method: "PUT",
    body: JSON.stringify(updateData),
  });
}

/**
 * Soft delete a class recording (Instructor / Admin).
 */
export async function deleteInstructorClassRecording(recordingId) {
  return apiFetch(`/instructor/recordings/${recordingId}`, {
    method: "DELETE",
  });
}

/* ============================================================================
 * Phase 7: Payments, Invoices, Webhooks & Refunds Client Methods
 * ============================================================================
 */

/**
 * Initiate checkout order for a course.
 */
export async function checkoutCourse(checkoutData) {
  return apiFetch("/payments/checkout", {
    method: "POST",
    body: JSON.stringify(checkoutData),
  });
}

/**
 * Server-side payment verification (activates enrollment and creates invoice).
 */
export async function verifyPayment(orderNumber, verifyData = {}) {
  return apiFetch(`/payments/verify/${orderNumber}`, {
    method: "POST",
    body: JSON.stringify(verifyData),
  });
}

/**
 * Get payment order details by order number.
 */
export async function fetchPaymentOrder(orderNumber) {
  return apiFetch(`/payments/orders/${orderNumber}`, {
    method: "GET",
  });
}

/**
 * Fetch official invoice by invoice number.
 */
export async function fetchInvoice(invoiceNumber) {
  return apiFetch(`/payments/invoices/${invoiceNumber}`, {
    method: "GET",
  });
}

/**
 * Get student's payment and invoice history.
 */
export async function fetchMyPaymentHistory(page = 1, perPage = 20) {
  return apiFetch(`/payments/my-history?page=${page}&per_page=${perPage}`, {
    method: "GET",
  });
}

/**
 * Submit refund request for a paid order.
 */
export async function submitRefundRequest(orderNumber, reason) {
  return apiFetch(`/payments/${orderNumber}/refund-request`, {
    method: "POST",
    body: JSON.stringify({ reason }),
  });
}

/**
 * Admin: List and filter all payments.
 */
export async function fetchAdminPayments({ status, gateway, search, page = 1, perPage = 20 } = {}) {
  const params = new URLSearchParams({ page: String(page), per_page: String(perPage) });
  if (status) params.append("status", status);
  if (gateway) params.append("gateway", gateway);
  if (search) params.append("search", search);
  return apiFetch(`/admin/payments?${params.toString()}`, {
    method: "GET",
  });
}

/**
 * Admin: List all refund requests.
 */
export async function fetchAdminRefunds({ status, page = 1, perPage = 20 } = {}) {
  const params = new URLSearchParams({ page: String(page), per_page: String(perPage) });
  if (status) params.append("status", status);
  return apiFetch(`/admin/refunds?${params.toString()}`, {
    method: "GET",
  });
}

/**
 * Admin: Approve or Reject a student refund request.
 */
export async function processAdminRefund(refundId, { action, admin_note } = {}) {
  return apiFetch(`/admin/refunds/${refundId}/process`, {
    method: "POST",
    body: JSON.stringify({ action, admin_note }),
  });
}

/* ============================================================================
 * Phase 8: Certificates & Course Reviews Client Methods
 * ============================================================================
 */

/**
 * Public certificate verification (no authentication required).
 */
export async function verifyCertificatePublic(certificateNumber) {
  return apiFetch(`/certificates/verify/${certificateNumber}`, {
    method: "GET",
  });
}

/**
 * Student claims course certificate upon fulfilling completion requirements.
 */
export async function claimCertificate(courseSlug) {
  return apiFetch(`/certificates/claim/${courseSlug}`, {
    method: "POST",
  });
}

/**
 * Student gets their earned certificates.
 */
export async function fetchMyCertificates(page = 1, perPage = 20) {
  return apiFetch(`/certificates/my-certificates?page=${page}&per_page=${perPage}`, {
    method: "GET",
  });
}

/**
 * Admin lists all platform certificates.
 */
export async function fetchAdminCertificates({ search, page = 1, perPage = 20 } = {}) {
  const params = new URLSearchParams({ page: String(page), per_page: String(perPage) });
  if (search) params.append("search", search);
  return apiFetch(`/admin/certificates?${params.toString()}`, {
    method: "GET",
  });
}

/**
 * Admin manually issues a certificate.
 */
export async function adminIssueCertificate({ student_id, course_id, title } = {}) {
  return apiFetch("/admin/certificates/issue", {
    method: "POST",
    body: JSON.stringify({ student_id, course_id, title }),
  });
}

/**
 * Admin revokes a certificate.
 */
export async function adminRevokeCertificate(certificateId, { revoked_reason } = {}) {
  return apiFetch(`/admin/certificates/${certificateId}/revoke`, {
    method: "POST",
    body: JSON.stringify({ revoked_reason }),
  });
}

/**
 * Public: Get reviews overview and star distribution for a course.
 */
export async function fetchCourseReviews(courseSlug) {
  return apiFetch(`/courses/${courseSlug}/reviews`, {
    method: "GET",
  });
}

/**
 * Student submits or updates review and star rating.
 */
export async function submitCourseReview(courseSlug, { rating, review_text } = {}) {
  return apiFetch(`/courses/${courseSlug}/reviews`, {
    method: "POST",
    body: JSON.stringify({ rating, review_text }),
  });
}

/**
 * Student fetches their own review for a course.
 */
export async function fetchMyCourseReview(courseSlug) {
  return apiFetch(`/courses/${courseSlug}/my-review`, {
    method: "GET",
  });
}

/**
 * Admin lists course reviews with status filter.
 */
export async function fetchAdminReviews({ status, page = 1, perPage = 20 } = {}) {
  const params = new URLSearchParams({ page: String(page), per_page: String(perPage) });
  if (status) params.append("status", status);
  return apiFetch(`/admin/reviews?${params.toString()}`, {
    method: "GET",
  });
}

/**
 * Admin moderates review status.
 */
export async function adminModerateReview(reviewId, { status, moderation_note } = {}) {
  return apiFetch(`/admin/reviews/${reviewId}/moderate`, {
    method: "POST",
    body: JSON.stringify({ status, moderation_note }),
  });
}

/**
 * Admin deletes a review.
 */
export async function adminDeleteReview(reviewId) {
  return apiFetch(`/admin/reviews/${reviewId}`, {
    method: "DELETE",
  });
}

// ============================================================================
// Phase 9: Blog / CMS Endpoints
// ============================================================================

/**
 * Fetch published blog articles with category/tag filtering and pagination.
 */
export async function fetchPublicBlogPosts({ category, tag, search, page = 1, limit = 10 } = {}) {
  const params = new URLSearchParams({ page: String(page), limit: String(limit) });
  if (category) params.append("category", category);
  if (tag) params.append("tag", tag);
  if (search) params.append("search", search);
  return apiFetch(`/blogs?${params.toString()}`, { method: "GET" });
}

/**
 * Fetch all active blog categories.
 */
export async function fetchPublicBlogCategories() {
  return apiFetch(`/blogs/categories`, { method: "GET" });
}

/**
 * Fetch full article content by slug.
 */
export async function fetchBlogBySlug(slug) {
  return apiFetch(`/blogs/${slug}`, { method: "GET" });
}

/**
 * Increment clap count for a blog post.
 */
export async function clapBlogPost(slug) {
  return apiFetch(`/blogs/${slug}/clap`, { method: "POST" });
}

/**
 * Author or Admin creates a new blog post.
 */
export async function createBlogPost(data) {
  return apiFetch(`/blogs`, {
    method: "POST",
    body: JSON.stringify(data),
  });
}

/**
 * Author or Admin updates a blog post.
 */
export async function updateBlogPost(postId, data) {
  return apiFetch(`/blogs/${postId}`, {
    method: "PUT",
    body: JSON.stringify(data),
  });
}

/**
 * Author or Admin deletes a blog post.
 */
export async function deleteBlogPost(postId) {
  return apiFetch(`/blogs/${postId}`, {
    method: "DELETE",
  });
}

// ============================================================================
// Phase 9: In-App Notifications
// ============================================================================

/**
 * Fetch current user's inbox notifications.
 */
export async function fetchMyNotifications({ unreadOnly = false, limit = 50 } = {}) {
  const params = new URLSearchParams({
    unread_only: String(unreadOnly),
    limit: String(limit),
  });
  return apiFetch(`/notifications/my?${params.toString()}`, { method: "GET" });
}

/**
 * Fetch badge count of unread notifications.
 */
export async function fetchUnreadNotificationCount() {
  return apiFetch(`/notifications/unread-count`, { method: "GET" });
}

/**
 * Mark a specific notification as read.
 */
export async function markNotificationRead(notificationId) {
  return apiFetch(`/notifications/${notificationId}/mark-read`, { method: "POST" });
}

/**
 * Mark all unread notifications as read.
 */
export async function markAllNotificationsRead() {
  return apiFetch(`/notifications/mark-all-read`, { method: "POST" });
}

// ============================================================================
// Phase 9: Admin System, Broadcast & Audit Logs
// ============================================================================

/**
 * Admin broadcasts an announcement to all or specific roles.
 */
export async function adminBroadcastNotification({ title, message, target_role, action_url } = {}) {
  return apiFetch(`/admin/notifications/broadcast`, {
    method: "POST",
    body: JSON.stringify({ title, message, target_role, action_url }),
  });
}

/**
 * Admin lists all platform system settings.
 */
export async function fetchAdminSystemSettings() {
  return apiFetch(`/admin/settings`, { method: "GET" });
}

/**
 * Admin updates or sets a platform setting.
 */
export async function adminUpdateSystemSetting(key, { value, description } = {}) {
  return apiFetch(`/admin/settings/${key}`, {
    method: "PUT",
    body: JSON.stringify({ value, description }),
  });
}








/**
 * Send a message to the Shikhbe Shobai AI Chatbot (Gemini API via backend).
 */
export async function sendChatMessage(message, history = []) {
  return apiFetch("/chat", {
    method: "POST",
    body: JSON.stringify({ message, history }),
  });
}

/**
 * Public: Fetch homepage hero slider images.
 */
export async function fetchHeroSlides() {
  return apiFetch("/hero-slides", { method: "GET" });
}

/**
 * Admin: Upload a new homepage hero slider image (multipart FormData).
 */
export async function uploadHeroSlide(file) {
  const baseUrl = getApiBaseUrl();
  const token = getAccessToken();
  const formData = new FormData();
  formData.append("file", file);

  const res = await fetch(`${baseUrl}/admin/hero-slides`, {
    method: "POST",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    credentials: "include",
    body: formData,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data?.error?.message || data?.detail || "Failed to upload slider image.");
  }
  return data;
}

/**
 * Admin: Delete a homepage hero slider image.
 */
export async function deleteHeroSlide(slideId) {
  return apiFetch(`/admin/hero-slides/${slideId}`, { method: "DELETE" });
}

/**
 * Admin: Upload multiple homepage hero slider images in a single request.
 */
export async function uploadHeroSlidesBatch(files) {
  const baseUrl = getApiBaseUrl();
  const buildForm = () => {
    const fd = new FormData();
    files.forEach((file) => fd.append("files", file));
    return fd;
  };

  const doPost = async (authToken) => {
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), 15000);
    try {
      return await fetch(`${baseUrl}/admin/hero-slides/batch`, {
        method: "POST",
        headers: authToken ? { Authorization: `Bearer ${authToken}` } : {},
        credentials: "include",
        body: buildForm(),
        signal: controller.signal,
      });
    } finally {
      clearTimeout(timeoutId);
    }
  };

  let res;
  try {
    let token = getAccessToken();
    res = await doPost(token);

    if (res.status === 401) {
      const rawRefresh = getRefreshToken();
      if (rawRefresh) {
        const refreshRes = await fetch(`${baseUrl}/auth/refresh`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          credentials: "include",
          body: JSON.stringify({ refresh_token: rawRefresh }),
        });
        if (refreshRes.ok) {
          const freshTokens = await refreshRes.json();
          setAuthSession({
            accessToken: freshTokens.access_token,
            refreshToken: freshTokens.refresh_token,
            user: freshTokens.user,
          });
          res = await doPost(freshTokens.access_token);
        }
      }
    }
  } catch (err) {
    if (err.name === "AbortError") {
      throw new Error("Backend server timed out (port 8000). Please restart the backend server.");
    }
    throw new Error("Unable to connect to backend server on port 8000.");
  }

  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data?.error?.message || data?.detail || "Failed to publish slider images.");
  }
  return data;
}

/* ============================================================================
 * Upcoming Live Interactive Batches (Public, Instructor & Admin)
 * ============================================================================
 */

export async function fetchUpcomingBatches() {
  return apiFetch("/upcoming-batches", { method: "GET" });
}

export async function fetchInstructorUpcomingBatches() {
  return apiFetch("/instructor/upcoming-batches", { method: "GET" });
}

export async function createInstructorUpcomingBatch(batchData) {
  return apiFetch("/instructor/upcoming-batches", {
    method: "POST",
    body: JSON.stringify(batchData),
  });
}

export async function fetchAdminUpcomingBatches() {
  return apiFetch("/admin/upcoming-batches", { method: "GET" });
}

export async function createAdminUpcomingBatch(batchData) {
  return apiFetch("/admin/upcoming-batches", {
    method: "POST",
    body: JSON.stringify(batchData),
  });
}

export async function approveAdminUpcomingBatch(batchId) {
  return apiFetch(`/admin/upcoming-batches/${batchId}/approve`, { method: "POST" });
}

export async function rejectAdminUpcomingBatch(batchId) {
  return apiFetch(`/admin/upcoming-batches/${batchId}/reject`, { method: "POST" });
}

export async function deleteAdminUpcomingBatch(batchId) {
  return apiFetch(`/admin/upcoming-batches/${batchId}`, { method: "DELETE" });
}

/**
 * Instructor: Create or delete a course category.
 */
export async function createInstructorCategory(categoryData) {
  return apiFetch("/instructor/categories", {
    method: "POST",
    body: JSON.stringify(categoryData),
  });
}

export async function deleteInstructorCategory(categoryId) {
  return apiFetch(`/instructor/categories/${categoryId}`, { method: "DELETE" });
}

/**
 * Upload a course thumbnail image (Instructor / Admin).
 */
export async function uploadCourseThumbnail(file) {
  const baseUrl = getApiBaseUrl();
  const formData = new FormData();
  formData.append("file", file);

  const token = getAccessToken();
  const res = await fetch(`${baseUrl}/instructor/upload-thumbnail`, {
    method: "POST",
    headers: token ? { Authorization: `Bearer ${token}` } : {},
    credentials: "include",
    body: formData,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data?.error?.message || data?.detail || "Failed to upload course image.");
  }
  return data;
}
