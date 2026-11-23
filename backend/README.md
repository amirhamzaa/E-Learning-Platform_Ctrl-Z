# Shikhbe Shobai LMS - User Authentication Service

Enterprise-grade User Authentication module built with **FastAPI**, **MongoDB (Motor)**, **Pydantic v2**, and **JWT**.

---

## 1. Technology Stack

- **Framework**: FastAPI (Asynchronous Python Web Framework)
- **Database**: MongoDB (via Motor async driver and PyMongo)
- **Validation & Serialization**: Pydantic v2 & Pydantic-Settings
- **Security & Password Hashing**: Argon2id (`argon2-cffi` - OWASP recommended standard)
- **Token Authorization**: JSON Web Tokens (`PyJWT`)
- **Server**: Uvicorn ASGI Server

---

## 2. Project Architecture

```text
backend/
├── app/
│   ├── __init__.py
│   ├── main.py              # FastAPI app instance, CORS, lifespan & error handlers
│   ├── core/
│   │   ├── __init__.py
│   │   ├── config.py        # Pydantic BaseSettings & env configuration
│   │   └── security.py      # Argon2 password hashing & JWT token encode/decode
│   ├── database/
│   │   ├── __init__.py
│   │   └── mongodb.py       # Async Motor database connection & index manager
│   ├── models/
│   │   ├── __init__.py
│   │   └── user.py          # MongoDB User document schema
│   ├── schemas/
│   │   ├── __init__.py
│   │   └── auth.py          # Pydantic request/response validation schemas
│   ├── routes/
│   │   ├── __init__.py
│   │   └── auth.py          # /api/v1/auth/register, /login, /me endpoints
│   ├── services/
│   │   ├── __init__.py
│   │   └── auth_service.py  # User registration, authentication & lookup business logic
│   └── dependencies/
│       ├── __init__.py
│       └── auth.py          # get_current_user JWT dependency (Bearer & Cookie)
│
├── tests/
│   ├── conftest.py          # Pytest fixtures & async mock DB setup
│   ├── test_auth.py         # Pytest async test suite
│   └── run_tests.py         # Direct test runner covering all 10 required test scenarios
│
├── .env.example             # Template for environment configuration
├── .gitignore               # Excludes secrets, venvs, and cache directories
├── pytest.ini               # Pytest async configuration
└── requirements.txt         # Pinned production and testing dependencies
```

---

## 3. MongoDB User Collection Structure

The `users` collection stores user documents according to the specification:

```json
{
  "_id": "ObjectId",
  "full_name": "Ariful Islam",
  "email": "ariful.islam@shikhbeshobai.com",
  "hashed_password": "$argon2id$v=19$m=65536,t=3,p=4$...",
  "role": "user",
  "is_active": true,
  "created_at": "2026-11-23T14:00:00Z",
  "updated_at": "2026-11-23T14:00:00Z"
}
```

- **Unique Index**: An active unique index is enforced on `email` (`uniq_email_idx`).
- **Normalization**: Emails are always trimmed and converted to lowercase before saving and querying.

---

## 4. API Endpoints

All endpoints use consistent JSON response structures:

```json
{
  "success": true,
  "message": "Human-readable status message",
  "data": { ... },
  "error": null
}
```

| Method | Endpoint | Description | Status Code |
|---|---|---|---|
| `POST` | `/api/v1/auth/register` | Register a new user with full name, unique email, strong password, and auto-dispatch OTP | `201 Created` |
| `POST` | `/api/v1/auth/send-otp` | Request a new 6-digit verification OTP code | `200 OK` |
| `POST` | `/api/v1/auth/verify-otp` | Validate 6-digit OTP code, mark email as verified, and return JWT | `200 OK` |
| `POST` | `/api/v1/auth/resend-otp` | Resend a fresh 6-digit OTP code (with 45s spam cooldown enforcement) | `200 OK` |
| `POST` | `/api/v1/auth/login` | Authenticate user credentials and receive JWT access token + HttpOnly cookie | `200 OK` |
| `GET` | `/api/v1/auth/me` | Retrieve profile of the currently authenticated user | `200 OK` |
| `GET` | `/health` | Health check probe | `200 OK` |
| `GET` | `/docs` | Swagger interactive API documentation | `200 OK` |
| `GET` | `/redoc` | ReDoc interactive API documentation | `200 OK` |

---

## 5. Quick Setup & Run Instructions

### Prerequisites
- Python 3.10+
- (Optional) Local MongoDB running on `mongodb://localhost:27017` or a MongoDB Atlas URI. If a local MongoDB daemon is not currently active, the backend automatically runs with an in-memory mock database for zero-config preview.

### Step 1: Create and Activate Virtual Environment
```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### Step 2: Install Dependencies
```powershell
pip install -r requirements.txt
```

### Step 3: Configure Environment Variables
Copy `.env.example` to `.env`:
```powershell
copy .env.example .env
```
Key settings in `.env`:
```env
MONGODB_URL="mongodb://localhost:27017"
DATABASE_NAME="shikhbe_shobai_lms"
JWT_SECRET_KEY="your_super_secret_production_key"
ACCESS_TOKEN_EXPIRE_MINUTES=1440
CORS_ORIGINS=["http://localhost:3000","http://127.0.0.1:3000","http://192.168.142.1:3000"]
```

### Step 4: Start the FastAPI Backend Server
```powershell
uvicorn app.main:app --reload --port 8000
```
- API Base: `http://localhost:8000`
- Swagger UI: `http://localhost:8000/docs`
- ReDoc UI: `http://localhost:8000/redoc`

---

## 6. Running the Automated Test Suite

Run all 10 verified test scenarios:

```powershell
.\.venv\Scripts\python.exe backend/tests/run_tests.py
```

### Verified Scenarios:
1. ✓ Successful user registration (`201 Created`, passwords hashed, no sensitive fields leaked)
2. ✓ Duplicate email rejection (`409 Conflict`, case-insensitive email check)
3. ✓ Invalid email format rejection (`422 Unprocessable Content`)
4. ✓ Weak password rejection (`422 Unprocessable Content` for short, letters-only, and mismatched passwords)
5. ✓ Successful login (`200 OK`, JWT access token, HttpOnly cookie set, user profile returned)
6. ✓ Incorrect password rejection (`401 Unauthorized`)
7. ✓ Unregistered email rejection (`401 Unauthorized`)
8. ✓ Accessing `/auth/me` without a token (`401 Unauthorized`)
9. ✓ Accessing `/auth/me` with a valid Bearer token (`200 OK`, returns user profile)
10. ✓ Accessing `/auth/me` with an expired or invalid token (`401 Unauthorized`)

---

## 7. Frontend Integration

- **API Client**: `lib/auth.js` provides `registerUser`, `loginUser`, `getCurrentUser`, and `logoutUser`.
- **Environment**: `.env.local` sets `NEXT_PUBLIC_API_URL=http://localhost:8000`.
- **Login Card**: `components/auth/LoginFormCard.jsx` submits credentials to `/api/v1/auth/login`, displays loading state, shows API errors, saves session, and redirects to `/student/dashboard`.
- **Registration Card**: `components/auth/RegisterFormCard.jsx` submits new user details to `/api/v1/auth/register`, validates inputs, shows API response messages, and redirects to `/login`.
- **Header Navigation**: `components/layout/Header.jsx` links the "Login" and "Register" buttons directly to `/login` and `/register`.
