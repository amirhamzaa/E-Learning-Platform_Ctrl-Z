#!/usr/bin/env python3
"""Seed Demo & Production Initial Data for Shikhbe Shobai LMS.

Creates standard categories, demo courses with curriculum, instructors,
blog articles, system settings, and sample assessments for local development
or fresh production instances.

Usage:
    python scripts/seed_demo_data.py [--clean]
"""

from __future__ import annotations

import argparse
import logging
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

# Ensure backend root is on sys.path
SCRIPT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = SCRIPT_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import settings
from app.core.security import hash_password
from app.db.session import SessionLocal
from app.models import (
    ApprovalStatus,
    Assignment,
    AssignmentSubmission,
    BlogCategory,
    BlogPost,
    BlogPostStatus,
    Category,
    Course,
    CourseInstructor,
    CourseLesson,
    CourseLevel,
    CourseSection,
    LessonType,
    Notification,
    NotificationType,
    PublishStatus,
    Quiz,
    QuizAttempt,
    QuizOption,
    QuizQuestion,
    SystemSetting,
    User,
    UserProfile,
    UserRole,
    UserStatus,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("seed_demo_data")


def seed_data() -> None:
    db = SessionLocal()
    try:
        logger.info("Connecting to database '%s' on %s:%s...", settings.MYSQL_DATABASE, settings.MYSQL_HOST, settings.MYSQL_PORT)

        # ---------------------------------------------------------------------
        # 1. System Settings
        # ---------------------------------------------------------------------
        default_settings = [
            ("platform_name", "Shikhbe Shobai LMS", "Platform brand name"),
            ("support_email", "support@shikhbeshobai.com", "Official support email"),
            ("support_phone", "+880 1700-000000", "Official support telephone number"),
            ("currency", "BDT", "Base platform currency code"),
            ("vat_percentage", "5.0", "Government VAT percentage"),
            ("enable_live_classes", "true", "Flag to toggle live class engine"),
            ("enable_blog_comments", "true", "Flag to enable public blog interactions"),
        ]
        for key, val, desc in default_settings:
            existing = db.query(SystemSetting).filter_by(key=key).first()
            if not existing:
                db.add(SystemSetting(key=key, value=val, description=desc))
        db.commit()
        logger.info("System settings seeded.")

        # ---------------------------------------------------------------------
        # 2. Categories
        # ---------------------------------------------------------------------
        categories_data = [
            ("Full-Stack Web Development", "full-stack-web-development", "Modern frontend and backend engineering courses."),
            ("Python & Cloud Architecture", "python-cloud-architecture", "Enterprise APIs, microservices, and cloud deployments."),
            ("UI/UX & Product Design", "ui-ux-product-design", "Figma to production UI/UX workflows."),
            ("Cyber Security & Ethical Hacking", "cyber-security", "Defensive and offensive cybersecurity mastery."),
        ]
        cat_map: dict[str, Category] = {}
        for name, slug, desc in categories_data:
            cat = db.query(Category).filter_by(slug=slug).first()
            if not cat:
                cat = Category(name=name, slug=slug, description=desc, is_active=True)
                db.add(cat)
                db.flush()
            cat_map[slug] = cat
        db.commit()
        logger.info("Categories verified (%d categories).", len(cat_map))

        # ---------------------------------------------------------------------
        # 3. Instructors & Demo Students
        # ---------------------------------------------------------------------
        instructors_data = [
            ("instructor.tanvir@shikhbeshobai.com", "Tanvir Rahman", "Lead Full-Stack Architect"),
            ("instructor.afsana@shikhbeshobai.com", "Afsana Mimi", "Principal UI/UX Designer"),
        ]
        inst_users: list[User] = []
        for idx, (email, full_name, headline) in enumerate(instructors_data, start=1):
            user = db.query(User).filter_by(email=email).first()
            if not user:
                user = User(
                    email=email,
                    password_hash=hash_password("Instructor#Secure2026"),
                    role=UserRole.INSTRUCTOR,
                    status=UserStatus.ACTIVE,
                    public_code=f"INS-0{idx}",
                    email_verified_at=datetime.now(timezone.utc),
                )
                db.add(user)
                db.flush()
                profile = UserProfile(
                    user_id=user.id,
                    full_name=full_name,
                    headline=headline,
                    bio=f"{headline} with over 8 years of industry engineering experience in Bangladesh and global remote startups.",
                )
                db.add(profile)
            inst_users.append(user)
        db.commit()
        logger.info("Instructors verified (%d instructors).", len(inst_users))

        # Demo Student
        demo_student_email = "student.demo@shikhbeshobai.com"
        demo_student = db.query(User).filter_by(email=demo_student_email).first()
        if not demo_student:
            demo_student = User(
                email=demo_student_email,
                password_hash=hash_password("Student#Secure2026"),
                role=UserRole.STUDENT,
                status=UserStatus.ACTIVE,
                public_code="STU-DEMO01",
                email_verified_at=datetime.now(timezone.utc),
            )
            db.add(demo_student)
            db.flush()
            db.add(UserProfile(user_id=demo_student.id, full_name="Arif Hossain", headline="Aspiring Full-Stack Software Engineer"))
            db.commit()
        logger.info("Demo student verified (%s).", demo_student_email)

        # ---------------------------------------------------------------------
        # 4. Courses & Curriculum
        # ---------------------------------------------------------------------
        course_slug = "mern-full-stack-mastery"
        mern_course = db.query(Course).filter_by(slug=course_slug).first()
        if not mern_course:
            admin_user = db.query(User).filter_by(role=UserRole.ADMIN).first()
            admin_id = admin_user.id if admin_user else 1

            mern_course = Course(
                title="Full-Stack MERN & Next.js Enterprise Mastery",
                slug=course_slug,
                short_description="Master enterprise React, Node.js, Next.js 15, and real-time live mentorship.",
                description="Comprehensive masterclass designed for developers aiming to build high-scale web products with real-time architectures, Stripe, and SSLCommerz.",
                category_id=cat_map["full-stack-web-development"].id,
                level=CourseLevel.ALL_LEVELS,
                price_bdt=12000,
                discount_price_bdt=9500,
                duration_label="4 Months • 48 Sessions",
                approval_status=ApprovalStatus.APPROVED,
                publish_status=PublishStatus.PUBLISHED,
                created_by_admin_id=admin_id,
                published_at=datetime.now(timezone.utc),
            )
            db.add(mern_course)
            db.flush()

            # Assign Tanvir
            db.add(
                CourseInstructor(
                    course_id=mern_course.id,
                    instructor_id=inst_users[0].id,
                    assigned_by_admin_id=admin_id,
                    can_edit_curriculum=True,
                    can_manage_live_classes=True,
                    can_grade_assessments=True,
                    is_active=True,
                )
            )

            # Section 1
            sec1 = CourseSection(
                course_id=mern_course.id,
                title="Module 01: Modern JavaScript & Async Fundamentals",
                sort_order=1,
                approval_status=ApprovalStatus.APPROVED,
                publish_status=PublishStatus.PUBLISHED,
                created_by=admin_id,
            )
            db.add(sec1)
            db.flush()

            # Lessons
            l1 = CourseLesson(
                course_id=mern_course.id,
                section_id=sec1.id,
                title="Lesson 01: ES6+ Deep Dive & Closures",
                slug=f"{course_slug}-lesson-01",
                lesson_type=LessonType.VIDEO,
                video_url="https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/BigBuckBunny.mp4",
                video_duration_seconds=1200,
                sort_order=1,
                is_preview=True,
                approval_status=ApprovalStatus.APPROVED,
                publish_status=PublishStatus.PUBLISHED,
                created_by=admin_id,
            )
            l2 = CourseLesson(
                course_id=mern_course.id,
                section_id=sec1.id,
                title="Lesson 02: Event Loop, Promises, and Microtasks",
                slug=f"{course_slug}-lesson-02",
                lesson_type=LessonType.VIDEO,
                video_url="https://commondatastorage.googleapis.com/gtv-videos-bucket/sample/ElephantsDream.mp4",
                video_duration_seconds=1800,
                sort_order=2,
                is_preview=False,
                approval_status=ApprovalStatus.APPROVED,
                publish_status=PublishStatus.PUBLISHED,
                created_by=admin_id,
            )
            db.add_all([l1, l2])
            db.commit()
            logger.info("Course '%s' created with curriculum.", mern_course.title)

        # ---------------------------------------------------------------------
        # 5. Blog Categories & Posts
        # ---------------------------------------------------------------------
        blog_cat = db.query(BlogCategory).filter_by(slug="career-insights").first()
        if not blog_cat:
            blog_cat = BlogCategory(
                name="Career & Industry Insights",
                slug="career-insights",
                description="Tips on breaking into tech and winning freelance contracts from Bangladesh.",
            )
            db.add(blog_cat)
            db.flush()

        post_slug = "top-10-skills-for-software-engineers-in-2026"
        blog_post = db.query(BlogPost).filter_by(slug=post_slug).first()
        if not blog_post:
            blog_post = BlogPost(
                title="Top 10 High-Income Skills for Bangladeshi Software Engineers in 2026",
                slug=post_slug,
                subtitle="A practical roadmap to becoming a global remote engineer with full-stack competence.",
                content="The tech landscape has evolved rapidly. Today, engineering leadership requires deep familiarity with cloud architectures, asynchronous pipelines, robust SQL optimization, and end-to-end type safety...",
                category_id=blog_cat.id,
                author_id=inst_users[0].id,
                status=BlogPostStatus.PUBLISHED,
                claps_count=42,
                published_at=datetime.now(timezone.utc),
            )
            db.add(blog_post)
            db.commit()
            logger.info("Demo blog post seeded: %s", post_slug)

        logger.info("Database seeding successfully completed!")
    except Exception as exc:
        db.rollback()
        logger.error("Seeding failed: %s", exc)
        raise
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Shikhbe Shobai LMS Database Demo Seeder")
    parser.parse_args()
    seed_data()


if __name__ == "__main__":
    main()
