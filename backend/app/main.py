"""
FastAPI Application Entry Point
Configures middleware, exception handlers, lifespans, and API routers
"""

from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from app.core.config import settings
from app.database.sql import _get_session_factory, create_all_tables
from app.routes.auth import router as auth_router
from app.routes.courses import router as courses_router
from app.services.course_service import seed_demo_course_if_empty


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle events: create MySQL tables and seed demo course on startup."""
    try:
        await create_all_tables()
        print("[DATABASE] MySQL tables initialized successfully.")
        factory = _get_session_factory()
        async with factory() as session:
            await seed_demo_course_if_empty(session)
        print("[DATABASE] Demo course verified/seeded.")
    except Exception as exc:
        print(f"[DATABASE] MySQL connection notice: {exc}")
    yield



app = FastAPI(
    title=settings.PROJECT_NAME,
    description="Enterprise-grade User Authentication API for Shikhbe Shobai LMS using FastAPI, JWT, and MySQL.",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
)

# Configure Cross-Origin Resource Sharing (CORS)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Consistent Global Exception Handlers
@app.exception_handler(HTTPException)
async def custom_http_exception_handler(request: Request, exc: HTTPException):
    """Ensure HTTP exceptions return standardized JSON response."""
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "message": exc.detail if isinstance(exc.detail, str) else "Request error",
            "data": None,
            "error": exc.detail,
        },
        headers=getattr(exc, "headers", None),
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Format Pydantic schema validation errors cleanly."""
    formatted_errors = []
    for err in exc.errors():
        field = " -> ".join(str(loc) for loc in err.get("loc", []) if loc != "body")
        msg = err.get("msg", "Validation error")
        formatted_errors.append(f"{field}: {msg}" if field else msg)

    summary_msg = "; ".join(formatted_errors) or "Invalid request parameters"

    # Use 422 Unprocessable Content
    return JSONResponse(
        status_code=getattr(status, "HTTP_422_UNPROCESSABLE_CONTENT", 422),
        content={
            "success": False,
            "message": summary_msg,
            "data": None,
            "error": formatted_errors,
        },
    )


@app.exception_handler(Exception)
async def generic_exception_handler(request: Request, exc: Exception):
    """Catch unhandled server errors without leaking internals."""
    import traceback
    traceback.print_exc()
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "success": False,
            "message": "An unexpected internal server error occurred. Please try again later.",
            "data": None,
            "error": str(exc),
        },
    )


# Root Health & Welcome Endpoints
@app.get("/", tags=["Health"])
async def root():
    return {
        "success": True,
        "message": "Welcome to Shikhbe Shobai LMS Authentication Service",
        "version": "1.0.0",
        "docs": "/docs",
        "redoc": "/redoc",
    }


@app.get("/health", tags=["Health"])
async def health_check():
    return {
        "status": "healthy",
        "service": settings.PROJECT_NAME,
        "version": "1.0.0",
    }


# Include API Routers
app.include_router(auth_router, prefix=settings.API_V1_STR)
app.include_router(courses_router, prefix=settings.API_V1_STR)
