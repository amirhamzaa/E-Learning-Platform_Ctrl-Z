"""API v1 router registry."""

from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin,
    admin_certificates_and_reviews,
    admin_courses,
    admin_enrollments,
    admin_payments,
    admin_system,
    assignments,
    auth,
    blogs,
    certificates,
    chat,
    course_reviews,
    courses,
    health,
    instructor,
    instructor_assessments,
    instructor_courses,
    instructor_live_classes,
    learning,
    live_classes,
    notifications,
    payments,
    quizzes,
    slider,
    student,
    upcoming_batches,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(users.router)
api_router.include_router(admin.router)
api_router.include_router(admin_courses.router)
api_router.include_router(admin_enrollments.router)
api_router.include_router(admin_payments.router)
api_router.include_router(admin_certificates_and_reviews.router)
api_router.include_router(instructor.router)
api_router.include_router(instructor_courses.router)
api_router.include_router(instructor_assessments.router)
api_router.include_router(instructor_live_classes.router)
api_router.include_router(courses.router)
api_router.include_router(course_reviews.router)
api_router.include_router(learning.router)
api_router.include_router(quizzes.router)
api_router.include_router(assignments.router)
api_router.include_router(live_classes.router)
api_router.include_router(payments.router)
api_router.include_router(certificates.router)
api_router.include_router(blogs.router)
api_router.include_router(notifications.router)
api_router.include_router(admin_system.router)
api_router.include_router(student.router)
api_router.include_router(chat.router)
api_router.include_router(slider.router)
api_router.include_router(upcoming_batches.router)

