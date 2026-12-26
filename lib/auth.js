/**
 * Shikhbe Shobai LMS - Frontend Authentication API Client
 * Connects Next.js UI to FastAPI backend endpoints:
 * - POST /api/v1/auth/register
 * - POST /api/v1/auth/login
 * - GET  /api/v1/auth/me
 */

// Use relative API path by default so Next.js rewrites proxy requests seamlessly without CORS or IP mismatch
const API_BASE_URL =
  process.env.NEXT_PUBLIC_API_URL !== undefined
    ? process.env.NEXT_PUBLIC_API_URL
    : "";

const TOKEN_KEY = "shikhbe_shobai_access_token";
const USER_KEY = "shikhbe_shobai_auth_user";

export function getStoredToken() {
  if (typeof window === "undefined") return null;
  return localStorage.getItem(TOKEN_KEY);
}

export function getStoredUser() {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem(USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

export function saveAuthSession(token, user) {
  if (typeof window === "undefined") return;
  if (token) localStorage.setItem(TOKEN_KEY, token);
  if (user) localStorage.setItem(USER_KEY, JSON.stringify(user));
}

export function clearAuthSession() {
  if (typeof window === "undefined") return;
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

/**
 * Register a new user
 * @param {Object} data { full_name, email, password, confirm_password }
 */
export async function registerUser(data) {
  const url = `${API_BASE_URL}/api/v1/auth/register`;
  let response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(data),
    });
  } catch (netErr) {
    throw new Error(
      "FastAPI backend is offline or unreachable on port 8000. Please start the backend server: .\\.venv\\Scripts\\uvicorn app.main:app --port 8000"
    );
  }

  const body = await response.json().catch(() => ({}));

  if (!response.ok) {
    const errorMsg =
      body.message ||
      (Array.isArray(body.error) ? body.error.join(", ") : body.error) ||
      body.detail ||
      (response.status >= 500
        ? "FastAPI backend (Port 8000) is unreachable. Please make sure the backend is running in terminal: python -m uvicorn app.main:app --port 8000"
        : "Registration failed. Please check your inputs and try again.");
    throw new Error(errorMsg);
  }

  return body;
}

/**
 * Authenticate user with email and password
 * @param {Object} data { email, password }
 */
export async function loginUser(data) {
  const url = `${API_BASE_URL}/api/v1/auth/login`;
  let response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      credentials: "include",
      body: JSON.stringify(data),
    });
  } catch (netErr) {
    throw new Error(
      "FastAPI backend is offline or unreachable on port 8000. Please start the backend server: .\\.venv\\Scripts\\uvicorn app.main:app --port 8000"
    );
  }

  const body = await response.json().catch(() => ({}));

  if (!response.ok) {
    const errorMsg =
      body.message ||
      (Array.isArray(body.error) ? body.error.join(", ") : body.error) ||
      body.detail ||
      "Invalid email or password.";
    throw new Error(errorMsg);
  }

  // Save session in localStorage for frontend client components
  if (body.data?.access_token) {
    saveAuthSession(body.data.access_token, body.data.user);
  }

  return body;
}

/**
 * Verify 6-digit email OTP
 * @param {Object} data { email, otp_code, purpose }
 */
export async function verifyOtp(data) {
  const url = `${API_BASE_URL}/api/v1/auth/verify-otp`;
  let response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      credentials: "include",
      body: JSON.stringify(data),
    });
  } catch (netErr) {
    throw new Error(
      "FastAPI backend is offline or unreachable on port 8000. Please start the backend server."
    );
  }

  const body = await response.json().catch(() => ({}));

  if (!response.ok) {
    const errorMsg =
      body.message ||
      (Array.isArray(body.error) ? body.error.join(", ") : body.error) ||
      body.detail ||
      "Invalid or expired OTP code.";
    throw new Error(errorMsg);
  }

  if (body.data?.access_token) {
    saveAuthSession(body.data.access_token, body.data.user);
  }

  return body;
}

/**
 * Resend 6-digit email OTP
 * @param {Object} data { email, purpose }
 */
export async function resendOtp(data) {
  const url = `${API_BASE_URL}/api/v1/auth/resend-otp`;
  let response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(data),
    });
  } catch (netErr) {
    throw new Error(
      "FastAPI backend is offline or unreachable on port 8000. Please start the backend server."
    );
  }

  const body = await response.json().catch(() => ({}));

  if (!response.ok) {
    const errorMsg =
      body.message ||
      (Array.isArray(body.error) ? body.error.join(", ") : body.error) ||
      body.detail ||
      "Failed to resend code. Please try again shortly.";
    throw new Error(errorMsg);
  }

  return body;
}

/**
 * Fetch current authenticated user profile
 */
export async function getCurrentUser() {
  const token = getStoredToken();
  const url = `${API_BASE_URL}/api/v1/auth/me`;
  const headers = {
    "Content-Type": "application/json",
  };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  const response = await fetch(url, {
    method: "GET",
    headers,
    credentials: "include",
  });

  const body = await response.json().catch(() => ({}));

  if (!response.ok) {
    const errorMsg = body.message || body.detail || "Unauthorized";
    throw new Error(errorMsg);
  }

  return body.data;
}

/**
 * Update current authenticated user profile
 * @param {Object} data
 */
export async function updateUserProfile(data) {
  const token =
    (typeof window !== "undefined" && localStorage.getItem("ss_access_token")) ||
    getStoredToken();
  const url = `${API_BASE_URL}/api/v1/users/me`;
  const headers = { "Content-Type": "application/json" };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(url, {
      method: "PATCH",
      headers,
      credentials: "include",
      body: JSON.stringify(data),
    });
  } catch {
    throw new Error("FastAPI backend is offline or unreachable on port 8000.");
  }

  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = body.error && typeof body.error === "string" ? ` (${body.error})` : "";
    throw new Error((body.message || body.detail || "Failed to update profile.") + detail);
  }

  if (body.data) {
    saveAuthSession(null, body.data);
  }
  return body.data;
}

/**
 * Change password for authenticated user
 * @param {Object} data { current_password, new_password, confirm_password }
 */
export async function changeUserPassword(data) {
  const token = getStoredToken();
  const url = `${API_BASE_URL}/api/v1/auth/change-password`;
  const headers = { "Content-Type": "application/json" };
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }

  let response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers,
      credentials: "include",
      body: JSON.stringify(data),
    });
  } catch {
    throw new Error("FastAPI backend is offline or unreachable on port 8000.");
  }

  const body = await response.json().catch(() => ({}));
  if (!response.ok) {
    const detail = body.error && typeof body.error === "string" ? ` (${body.error})` : "";
    throw new Error((body.message || body.detail || "Failed to update password.") + detail);
  }
  return body;
}

/**
 * Log out user
 */
export function logoutUser() {
  clearAuthSession();
  if (typeof window !== "undefined") {
    window.location.href = "/login";
  }
}
