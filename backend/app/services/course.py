"""Course and curriculum service logic (Phase 3).

Enforces:
- Admin ultimate authority over courses, categories, publishing, and content moderation
- Strict instructor assignment checks (instructors only manage courses assigned to them)
- Immediate assignment revocation cutting access without deleting historical content
- Mandatory content approval (draft -> pending_review -> approved/rejected)
- Revision isolation (approved live lessons remain live while instructor edits await review)
- Public student filtering (only published courses and approved curriculum visible)
"""

from datetime import datetime, timezone
import re
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.models.course import (
    ApprovalStatus,
    Category,
    ContentRevision,
    Course,
    CourseInstructor,
    CourseLesson,
    CourseLevel,
    CourseSection,
    LessonType,
    PublishStatus,
)
from app.models.user import User, UserRole, UserStatus
from app.schemas.course import (
    CategoryCreate,
    CategoryUpdate,
    ContentRevisionResponse,
    CourseCreate,
    CourseDetailResponse,
    CourseInstructorResponse,
    CourseResponse,
    CourseUpdate,
    LessonCreate,
    LessonResponse,
    LessonUpdate,
    SectionCreate,
    SectionDetailResponse,
    SectionUpdate,
)
from app.services.audit import log_security_event


def get_utc_now() -> datetime:
    """Return naive UTC timestamp matching MySQL DateTime column format."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


def slugify(text: str) -> str:
    """Convert string to clean SEO-friendly lowercase slug."""
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    return text.strip("-")


def generate_unique_slug(db: Session, model: Any, title: str, current_id: int | None = None) -> str:
    """Generate collision-free slug e.g. web-development-2."""
    base_slug = slugify(title)
    if not base_slug:
        base_slug = "item"

    slug = base_slug
    counter = 1
    while True:
        query = db.query(model.id).filter(model.slug == slug)
        if current_id is not None:
            query = query.filter(model.id != current_id)
        exists = query.first()
        if not exists:
            return slug
        counter += 1
        slug = f"{base_slug}-{counter}"


# ============================================================================
# 1. Category Service
# ============================================================================

def list_categories(db: Session, is_active_only: bool = False) -> list[Category]:
    """Retrieve all categories with course counts."""
    query = db.query(Category)
    if is_active_only:
        query = query.filter(Category.is_active.is_(True))
    return query.order_by(Category.name.asc()).all()


def get_category_by_id(db: Session, category_id: int) -> Category:
    """Get category by ID or raise 404."""
    cat = db.query(Category).filter(Category.id == category_id).first()
    if not cat:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Category with ID {category_id} was not found.",
        )
    return cat


def create_category(db: Session, data: CategoryCreate, admin_id: int) -> Category:
    """Create a new course category (Admin only)."""
    slug = data.slug.strip() if data.slug else generate_unique_slug(db, Category, data.name)
    existing_name = db.query(Category).filter(Category.name == data.name.strip()).first()
    if existing_name:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"A category named '{data.name}' already exists.",
        )

    existing_slug = db.query(Category).filter(Category.slug == slug).first()
    if existing_slug:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Category slug '{slug}' is already in use.",
        )

    cat = Category(
        name=data.name.strip(),
        slug=slug,
        description=data.description,
        image_path=data.image_path,
        is_active=data.is_active,
    )
    db.add(cat)
    db.flush()

    log_security_event(
        db,
        action="category_created",
        entity_type="category",
        entity_id=cat.id,
        actor_user_id=admin_id,
        actor_role="admin",
        after_state={"name": cat.name, "slug": cat.slug},
    )
    db.commit()
    db.refresh(cat)
    return cat


def update_category(db: Session, category_id: int, data: CategoryUpdate, admin_id: int) -> Category:
    """Update existing category details (Admin only)."""
    cat = get_category_by_id(db, category_id)

    if data.name is not None and data.name.strip() != cat.name:
        dup_name = db.query(Category).filter(Category.name == data.name.strip(), Category.id != category_id).first()
        if dup_name:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Another category named '{data.name}' already exists.",
            )
        cat.name = data.name.strip()

    if data.slug is not None and data.slug.strip() != cat.slug:
        clean_slug = slugify(data.slug)
        dup_slug = db.query(Category).filter(Category.slug == clean_slug, Category.id != category_id).first()
        if dup_slug:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Category slug '{clean_slug}' is already in use.",
            )
        cat.slug = clean_slug

    if data.description is not None:
        cat.description = data.description
    if data.image_path is not None:
        cat.image_path = data.image_path
    if data.is_active is not None:
        cat.is_active = data.is_active

    log_security_event(
        db,
        action="category_updated",
        entity_type="category",
        entity_id=cat.id,
        actor_user_id=admin_id,
        actor_role="admin",
        after_state={"name": cat.name, "is_active": cat.is_active},
    )
    db.commit()
    db.refresh(cat)
    return cat


def delete_category(db: Session, category_id: int, admin_id: int) -> None:
    """Delete an unused category. Prevents deletion if referenced by active courses."""
    cat = get_category_by_id(db, category_id)
    courses_count = db.query(Course).filter(Course.category_id == category_id, Course.deleted_at.is_(None)).count()
    if courses_count > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Cannot delete category '{cat.name}' because {courses_count} course(s) are assigned to it. Reassign courses first.",
        )

    log_security_event(
        db,
        action="category_deleted",
        entity_type="category",
        entity_id=cat.id,
        actor_user_id=admin_id,
        actor_role="admin",
        before_state={"name": cat.name, "slug": cat.slug},
    )
    db.delete(cat)
    db.commit()


# ============================================================================
# 2. Instructor Assignment Logic & Verification
# ============================================================================

def verify_instructor_course_access(db: Session, course_id: int, user: User) -> CourseInstructor:
    """Verify caller is authorized to manage course.
    
    Admins automatically have full platform access.
    Instructors must have an active assignment row (is_active=True, revoked_at=None).
    """
    if user.role == UserRole.ADMIN:
        # Return a synthetic or active assignment representation for Admin
        return None

    if user.role != UserRole.INSTRUCTOR:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only assigned instructors or administrators can access this course workspace.",
        )

    assignment = (
        db.query(CourseInstructor)
        .filter(
            CourseInstructor.course_id == course_id,
            CourseInstructor.instructor_id == user.id,
            CourseInstructor.is_active.is_(True),
            CourseInstructor.revoked_at.is_(None),
        )
        .first()
    )

    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You are not an assigned instructor for this course.",
        )

    return assignment


def assign_instructor_to_course(
    db: Session,
    course_id: int,
    instructor_id: int,
    admin_id: int,
    permissions: dict[str, bool] | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> CourseInstructor:
    """Assign an instructor to a course (Admin only)."""
    course = get_course_by_id(db, course_id, include_deleted=False)
    instructor = db.query(User).filter(User.id == instructor_id).first()
    if not instructor or instructor.role != UserRole.INSTRUCTOR:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Target user does not exist or does not hold the Instructor role.",
        )

    perms = permissions or {}
    existing = (
        db.query(CourseInstructor)
        .filter(CourseInstructor.course_id == course_id, CourseInstructor.instructor_id == instructor_id)
        .first()
    )

    now = get_utc_now()
    if existing:
        if existing.is_active and existing.revoked_at is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Instructor '{instructor.email}' is already actively assigned to this course.",
            )
        # Reactivate revoked assignment
        existing.is_active = True
        existing.revoked_at = None
        existing.revoked_by_admin_id = None
        existing.assigned_at = now
        existing.assigned_by_admin_id = admin_id
        for key, val in perms.items():
            if hasattr(existing, key):
                setattr(existing, key, val)
        assignment = existing
    else:
        assignment = CourseInstructor(
            course_id=course_id,
            instructor_id=instructor_id,
            assigned_by_admin_id=admin_id,
            can_edit_curriculum=perms.get("can_edit_curriculum", True),
            can_manage_live_classes=perms.get("can_manage_live_classes", True),
            can_upload_recordings=perms.get("can_upload_recordings", True),
            can_grade_assessments=perms.get("can_grade_assessments", True),
            can_manage_attendance=perms.get("can_manage_attendance", True),
            is_active=True,
            assigned_at=now,
        )
        db.add(assignment)

    log_security_event(
        db,
        action="instructor_assigned_to_course",
        entity_type="course_instructor",
        entity_id=course_id,
        actor_user_id=admin_id,
        actor_role="admin",
        after_state={"instructor_id": instructor_id, "course_id": course_id},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(assignment)
    return assignment


def revoke_instructor_from_course(
    db: Session,
    course_id: int,
    instructor_id: int,
    admin_id: int,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> None:
    """Revoke an instructor's course access immediately (Admin only). Preserves all historical content."""
    assignment = (
        db.query(CourseInstructor)
        .filter(
            CourseInstructor.course_id == course_id,
            CourseInstructor.instructor_id == instructor_id,
            CourseInstructor.is_active.is_(True),
        )
        .first()
    )

    if not assignment:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Active instructor assignment not found for this course.",
        )

    now = get_utc_now()
    assignment.is_active = False
    assignment.revoked_at = now
    assignment.revoked_by_admin_id = admin_id

    log_security_event(
        db,
        action="instructor_assignment_revoked",
        entity_type="course_instructor",
        entity_id=course_id,
        actor_user_id=admin_id,
        actor_role="admin",
        before_state={"instructor_id": instructor_id, "course_id": course_id},
        after_state={"revoked_at": now.isoformat()},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()


# ============================================================================
# 3. Course Management Service (Admin Control)
# ============================================================================

def get_course_by_id(db: Session, course_id: int, include_deleted: bool = False) -> Course:
    """Retrieve course by ID or raise 404."""
    query = (
        db.query(Course)
        .options(
            joinedload(Course.category),
            joinedload(Course.instructor_assignments).joinedload(CourseInstructor.instructor).joinedload(User.profile),
            joinedload(Course.sections).joinedload(CourseSection.lessons),
        )
        .filter(Course.id == course_id)
    )
    if not include_deleted:
        query = query.filter(Course.deleted_at.is_(None))
    course = query.first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Course with ID {course_id} was not found.",
        )
    return course


def get_course_by_slug(db: Session, slug: str, include_deleted: bool = False) -> Course:
    """Retrieve course by slug or raise 404."""
    query = (
        db.query(Course)
        .options(
            joinedload(Course.category),
            joinedload(Course.instructor_assignments).joinedload(CourseInstructor.instructor).joinedload(User.profile),
            joinedload(Course.sections).joinedload(CourseSection.lessons),
        )
        .filter(Course.slug == slug)
    )
    if not include_deleted:
        query = query.filter(Course.deleted_at.is_(None))
    course = query.first()
    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Course with slug '{slug}' was not found.",
        )
    return course


def create_course(
    db: Session,
    data: CourseCreate,
    admin_id: int,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> Course:
    """Create a new official course (Admin only)."""
    # Verify category exists and is active
    category = get_category_by_id(db, data.category_id)
    if not category.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Selected category '{category.name}' is inactive. Please choose an active category.",
        )

    # Validate or generate unique slug
    if data.slug:
        clean_slug = slugify(data.slug)
        existing = db.query(Course).filter(Course.slug == clean_slug).first()
        if existing:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Course slug '{clean_slug}' is already taken.",
            )
        slug = clean_slug
    else:
        slug = generate_unique_slug(db, Course, data.title)

    course = Course(
        category_id=data.category_id,
        created_by_admin_id=admin_id,
        title=data.title.strip(),
        slug=slug,
        short_description=data.short_description,
        description=data.description,
        thumbnail_path=data.thumbnail_path,
        level=data.level,
        language=data.language,
        duration_label=data.duration_label,
        price_bdt=data.price_bdt,
        discount_price_bdt=data.discount_price_bdt,
        learning_outcomes=data.learning_outcomes,
        requirements=data.requirements,
        what_you_will_learn=data.what_you_will_learn,
        approval_status=ApprovalStatus.DRAFT,
        publish_status=PublishStatus.UNPUBLISHED,
    )
    db.add(course)
    db.flush()

    # Assign instructors if requested
    if data.assigned_instructor_ids:
        for inst_id in data.assigned_instructor_ids:
            assign_instructor_to_course(
                db,
                course_id=course.id,
                instructor_id=inst_id,
                admin_id=admin_id,
                ip_address=ip_address,
                user_agent=user_agent,
            )

    log_security_event(
        db,
        action="course_created",
        entity_type="course",
        entity_id=course.id,
        actor_user_id=admin_id,
        actor_role="admin",
        after_state={"title": course.title, "slug": course.slug},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(course)
    return course


def update_course(
    db: Session,
    course_id: int,
    data: CourseUpdate,
    actor_id: int,
    actor_role: str,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> Course:
    """Update course metadata (Admin authority)."""
    course = get_course_by_id(db, course_id)

    if data.category_id is not None:
        cat = get_category_by_id(db, data.category_id)
        course.category_id = cat.id

    if data.title is not None:
        course.title = data.title.strip()

    if data.slug is not None:
        clean_slug = slugify(data.slug)
        dup = db.query(Course).filter(Course.slug == clean_slug, Course.id != course_id).first()
        if dup:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Course slug '{clean_slug}' is already taken.",
            )
        course.slug = clean_slug

    if data.short_description is not None:
        course.short_description = data.short_description
    if data.description is not None:
        course.description = data.description
    if data.thumbnail_path is not None:
        course.thumbnail_path = data.thumbnail_path
    if data.level is not None:
        course.level = data.level
    if data.language is not None:
        course.language = data.language
    if data.duration_label is not None:
        course.duration_label = data.duration_label
    if data.price_bdt is not None:
        course.price_bdt = data.price_bdt
    if data.discount_price_bdt is not None:
        course.discount_price_bdt = data.discount_price_bdt
    if data.learning_outcomes is not None:
        course.learning_outcomes = data.learning_outcomes
    if data.requirements is not None:
        course.requirements = data.requirements
    if data.what_you_will_learn is not None:
        course.what_you_will_learn = data.what_you_will_learn

    log_security_event(
        db,
        action="course_updated",
        entity_type="course",
        entity_id=course.id,
        actor_user_id=actor_id,
        actor_role=actor_role,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(course)
    return course


def publish_course(
    db: Session,
    course_id: int,
    admin_id: int,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> Course:
    """Publish a course to make it visible to students (Admin only).
    
    Strict validation rule:
    A course must have at least one approved section and at least one approved lesson.
    Unapproved or empty curriculum blocks course publication.
    """
    course = get_course_by_id(db, course_id)
    if course.deleted_at is not None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot publish a deleted course.",
        )

    # Check for approved curriculum content
    approved_sections_count = (
        db.query(CourseSection)
        .filter(
            CourseSection.course_id == course_id,
            CourseSection.approval_status == ApprovalStatus.APPROVED,
            CourseSection.deleted_at.is_(None),
        )
        .count()
    )

    approved_lessons_count = (
        db.query(CourseLesson)
        .filter(
            CourseLesson.course_id == course_id,
            CourseLesson.approval_status == ApprovalStatus.APPROVED,
            CourseLesson.deleted_at.is_(None),
        )
        .count()
    )

    if approved_sections_count == 0 or approved_lessons_count == 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Course publication blocked: Course requires at least 1 approved section and 1 approved lesson. "
                f"Currently approved: {approved_sections_count} section(s), {approved_lessons_count} lesson(s)."
            ),
        )

    now = get_utc_now()
    course.publish_status = PublishStatus.PUBLISHED
    course.approval_status = ApprovalStatus.APPROVED
    course.published_at = now

    # Also ensure approved sections and lessons are marked published
    db.query(CourseSection).filter(
        CourseSection.course_id == course_id,
        CourseSection.approval_status == ApprovalStatus.APPROVED,
    ).update({"publish_status": PublishStatus.PUBLISHED})

    db.query(CourseLesson).filter(
        CourseLesson.course_id == course_id,
        CourseLesson.approval_status == ApprovalStatus.APPROVED,
    ).update({"publish_status": PublishStatus.PUBLISHED})

    log_security_event(
        db,
        action="course_published",
        entity_type="course",
        entity_id=course.id,
        actor_user_id=admin_id,
        actor_role="admin",
        after_state={"publish_status": "published", "published_at": now.isoformat()},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(course)
    return course


def unpublish_course(
    db: Session,
    course_id: int,
    admin_id: int,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> Course:
    """Unpublish a course immediately, hiding it from public catalog (Admin only)."""
    course = get_course_by_id(db, course_id)
    course.publish_status = PublishStatus.UNPUBLISHED

    log_security_event(
        db,
        action="course_unpublished",
        entity_type="course",
        entity_id=course.id,
        actor_user_id=admin_id,
        actor_role="admin",
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(course)
    return course


def archive_course(
    db: Session,
    course_id: int,
    admin_id: int,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> Course:
    """Archive a course (Admin only)."""
    course = get_course_by_id(db, course_id)
    course.publish_status = PublishStatus.ARCHIVED

    log_security_event(
        db,
        action="course_archived",
        entity_type="course",
        entity_id=course.id,
        actor_user_id=admin_id,
        actor_role="admin",
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(course)
    return course


def restore_course(
    db: Session,
    course_id: int,
    admin_id: int,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> Course:
    """Restore an archived course to unpublished status (Admin only)."""
    course = get_course_by_id(db, course_id)
    course.publish_status = PublishStatus.UNPUBLISHED

    log_security_event(
        db,
        action="course_restored",
        entity_type="course",
        entity_id=course.id,
        actor_user_id=admin_id,
        actor_role="admin",
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(course)
    return course


def delete_course(
    db: Session,
    course_id: int,
    admin_id: int,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> None:
    """Soft-delete a course (Admin only). Preserves historical records and audit trail."""
    course = get_course_by_id(db, course_id)
    now = get_utc_now()
    course.deleted_at = now
    course.publish_status = PublishStatus.UNPUBLISHED

    log_security_event(
        db,
        action="course_soft_deleted",
        entity_type="course",
        entity_id=course.id,
        actor_user_id=admin_id,
        actor_role="admin",
        after_state={"deleted_at": now.isoformat()},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()


# ============================================================================
# 4. Curriculum: Sections & Lessons Management
# ============================================================================

def create_section(
    db: Session,
    course_id: int,
    data: SectionCreate,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> CourseSection:
    """Create a new section in a course."""
    verify_instructor_course_access(db, course_id, user)

    # Next sort order if not provided
    max_order = (
        db.query(func.max(CourseSection.sort_order))
        .filter(CourseSection.course_id == course_id, CourseSection.deleted_at.is_(None))
        .scalar()
        or 0
    )
    sort_order = data.sort_order if data.sort_order > 1 else max_order + 1

    section = CourseSection(
        course_id=course_id,
        title=data.title.strip(),
        description=data.description,
        sort_order=sort_order,
        approval_status=ApprovalStatus.DRAFT,
        publish_status=PublishStatus.UNPUBLISHED,
        created_by=user.id,
    )
    db.add(section)
    db.flush()

    log_security_event(
        db,
        action="section_created",
        entity_type="course_section",
        entity_id=section.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        after_state={"title": section.title, "course_id": course_id},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(section)
    return section


def update_section(
    db: Session,
    section_id: int,
    data: SectionUpdate,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> CourseSection:
    """Update section title/description/ordering."""
    section = db.query(CourseSection).filter(CourseSection.id == section_id, CourseSection.deleted_at.is_(None)).first()
    if not section:
        raise HTTPException(status_code=404, detail="Section not found.")

    verify_instructor_course_access(db, section.course_id, user)

    if data.title is not None:
        section.title = data.title.strip()
    if data.description is not None:
        section.description = data.description
    if data.sort_order is not None:
        section.sort_order = data.sort_order

    section.updated_by = user.id

    log_security_event(
        db,
        action="section_updated",
        entity_type="course_section",
        entity_id=section.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(section)
    return section


def delete_section(
    db: Session,
    section_id: int,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> None:
    """Delete a section and its lessons."""
    section = db.query(CourseSection).filter(CourseSection.id == section_id, CourseSection.deleted_at.is_(None)).first()
    if not section:
        raise HTTPException(status_code=404, detail="Section not found.")

    verify_instructor_course_access(db, section.course_id, user)

    now = get_utc_now()
    section.deleted_at = now
    # Soft delete lessons
    db.query(CourseLesson).filter(CourseLesson.section_id == section_id).update({"deleted_at": now})

    log_security_event(
        db,
        action="section_deleted",
        entity_type="course_section",
        entity_id=section.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()


def create_lesson(
    db: Session,
    course_id: int,
    section_id: int,
    data: LessonCreate,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> CourseLesson:
    """Create a new lesson inside an authorized section."""
    verify_instructor_course_access(db, course_id, user)

    section = db.query(CourseSection).filter(CourseSection.id == section_id, CourseSection.course_id == course_id).first()
    if not section:
        raise HTTPException(status_code=404, detail="Target section does not belong to this course.")

    max_order = (
        db.query(func.max(CourseLesson.sort_order))
        .filter(CourseLesson.section_id == section_id, CourseLesson.deleted_at.is_(None))
        .scalar()
        or 0
    )
    sort_order = data.sort_order if data.sort_order > 1 else max_order + 1
    slug = data.slug.strip() if data.slug else slugify(data.title)

    lesson = CourseLesson(
        course_id=course_id,
        section_id=section_id,
        title=data.title.strip(),
        slug=slug,
        description=data.description,
        learning_objectives=data.learning_objectives,
        lesson_type=data.lesson_type,
        video_url=data.video_url,
        video_duration_seconds=data.video_duration_seconds,
        resource_metadata=data.resource_metadata,
        is_preview=data.is_preview,
        sort_order=sort_order,
        approval_status=ApprovalStatus.DRAFT,
        publish_status=PublishStatus.UNPUBLISHED,
        created_by=user.id,
    )
    db.add(lesson)
    db.flush()

    log_security_event(
        db,
        action="lesson_created",
        entity_type="course_lesson",
        entity_id=lesson.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        after_state={"title": lesson.title, "section_id": section_id},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(lesson)
    return lesson


def update_lesson(
    db: Session,
    lesson_id: int,
    data: LessonUpdate,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> tuple[CourseLesson, ContentRevision | None]:
    """Update lesson content with version control isolation.
    
    CRITICAL WORKFLOW RULE:
    If an instructor edits an approved & published lesson:
    1. The live lesson remains live and visible to students in its last approved state.
    2. A new ContentRevision is stored separately as PENDING_REVIEW.
    3. The revision does not leak to students until Admin approves.
    
    If the lesson is currently Draft or Rejected, it is updated in-place.
    """
    lesson = db.query(CourseLesson).filter(CourseLesson.id == lesson_id, CourseLesson.deleted_at.is_(None)).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found.")

    verify_instructor_course_access(db, lesson.course_id, user)

    # Check if lesson is live and edited by Instructor
    if (
        user.role == UserRole.INSTRUCTOR
        and lesson.approval_status == ApprovalStatus.APPROVED
        and lesson.publish_status == PublishStatus.PUBLISHED
    ):
        # Create Content Revision to keep live lesson untouched
        revision_payload = {
            "title": data.title.strip() if data.title else lesson.title,
            "slug": data.slug if data.slug else lesson.slug,
            "description": data.description if data.description is not None else lesson.description,
            "learning_objectives": (
                data.learning_objectives if data.learning_objectives is not None else lesson.learning_objectives
            ),
            "lesson_type": data.lesson_type.value if data.lesson_type else lesson.lesson_type.value,
            "video_url": data.video_url if data.video_url is not None else lesson.video_url,
            "video_duration_seconds": (
                data.video_duration_seconds if data.video_duration_seconds is not None else lesson.video_duration_seconds
            ),
            "resource_metadata": (
                data.resource_metadata if data.resource_metadata is not None else lesson.resource_metadata
            ),
            "is_preview": data.is_preview if data.is_preview is not None else lesson.is_preview,
            "sort_order": data.sort_order if data.sort_order is not None else lesson.sort_order,
        }

        # Calculate next version number
        current_max_ver = (
            db.query(func.max(ContentRevision.version_number))
            .filter(ContentRevision.entity_type == "lesson", ContentRevision.entity_id == lesson.id)
            .scalar()
            or 1
        )

        revision = ContentRevision(
            course_id=lesson.course_id,
            entity_type="lesson",
            entity_id=lesson.id,
            version_number=current_max_ver + 1,
            title=revision_payload["title"],
            payload_json=revision_payload,
            status=ApprovalStatus.PENDING_REVIEW,
            submitted_by=user.id,
            submitted_at=get_utc_now(),
        )
        db.add(revision)

        log_security_event(
            db,
            action="live_lesson_revision_submitted",
            entity_type="content_revision",
            entity_id=lesson.id,
            actor_user_id=user.id,
            actor_role=user.role.value,
            after_state={"version": revision.version_number},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        db.refresh(revision)
        return lesson, revision

    # Normal in-place edit for Draft / Rejected / Admin edit
    if data.title is not None:
        lesson.title = data.title.strip()
    if data.slug is not None:
        lesson.slug = data.slug.strip()
    if data.description is not None:
        lesson.description = data.description
    if data.learning_objectives is not None:
        lesson.learning_objectives = data.learning_objectives
    if data.lesson_type is not None:
        lesson.lesson_type = data.lesson_type
    if data.video_url is not None:
        lesson.video_url = data.video_url
    if data.video_duration_seconds is not None:
        lesson.video_duration_seconds = data.video_duration_seconds
    if data.resource_metadata is not None:
        lesson.resource_metadata = data.resource_metadata
    if data.is_preview is not None:
        lesson.is_preview = data.is_preview
    if data.sort_order is not None:
        lesson.sort_order = data.sort_order

    lesson.updated_by = user.id

    log_security_event(
        db,
        action="lesson_updated",
        entity_type="course_lesson",
        entity_id=lesson.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(lesson)
    return lesson, None


def delete_lesson(
    db: Session,
    lesson_id: int,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> None:
    """Soft delete a lesson."""
    lesson = db.query(CourseLesson).filter(CourseLesson.id == lesson_id, CourseLesson.deleted_at.is_(None)).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found.")

    verify_instructor_course_access(db, lesson.course_id, user)

    now = get_utc_now()
    lesson.deleted_at = now
    lesson.publish_status = PublishStatus.UNPUBLISHED

    log_security_event(
        db,
        action="lesson_deleted",
        entity_type="course_lesson",
        entity_id=lesson.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()


# ============================================================================
# 5. Content Moderation: Submission & Admin Review Workflow
# ============================================================================

def submit_lesson_for_review(
    db: Session,
    lesson_id: int,
    user: User,
    notes: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> ContentRevision:
    """Instructor submits a lesson draft for Admin approval."""
    lesson = db.query(CourseLesson).filter(CourseLesson.id == lesson_id, CourseLesson.deleted_at.is_(None)).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Lesson not found.")

    verify_instructor_course_access(db, lesson.course_id, user)

    now = get_utc_now()
    lesson.approval_status = ApprovalStatus.PENDING_REVIEW

    payload = {
        "title": lesson.title,
        "slug": lesson.slug,
        "description": lesson.description,
        "learning_objectives": lesson.learning_objectives,
        "lesson_type": lesson.lesson_type.value,
        "video_url": lesson.video_url,
        "video_duration_seconds": lesson.video_duration_seconds,
        "resource_metadata": lesson.resource_metadata,
        "is_preview": lesson.is_preview,
        "sort_order": lesson.sort_order,
        "notes": notes,
    }

    current_max_ver = (
        db.query(func.max(ContentRevision.version_number))
        .filter(ContentRevision.entity_type == "lesson", ContentRevision.entity_id == lesson.id)
        .scalar()
        or 0
    )

    revision = ContentRevision(
        course_id=lesson.course_id,
        entity_type="lesson",
        entity_id=lesson.id,
        version_number=current_max_ver + 1,
        title=lesson.title,
        payload_json=payload,
        status=ApprovalStatus.PENDING_REVIEW,
        submitted_by=user.id,
        submitted_at=now,
    )
    db.add(revision)

    log_security_event(
        db,
        action="lesson_submitted_for_review",
        entity_type="course_lesson",
        entity_id=lesson.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        after_state={"revision_id": revision.id},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(revision)
    return revision


def submit_section_for_review(
    db: Session,
    section_id: int,
    user: User,
    notes: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> ContentRevision:
    """Instructor submits section module for Admin approval."""
    section = db.query(CourseSection).filter(CourseSection.id == section_id, CourseSection.deleted_at.is_(None)).first()
    if not section:
        raise HTTPException(status_code=404, detail="Section not found.")

    verify_instructor_course_access(db, section.course_id, user)

    now = get_utc_now()
    section.approval_status = ApprovalStatus.PENDING_REVIEW

    payload = {
        "title": section.title,
        "description": section.description,
        "sort_order": section.sort_order,
        "notes": notes,
    }

    current_max_ver = (
        db.query(func.max(ContentRevision.version_number))
        .filter(ContentRevision.entity_type == "section", ContentRevision.entity_id == section.id)
        .scalar()
        or 0
    )

    revision = ContentRevision(
        course_id=section.course_id,
        entity_type="section",
        entity_id=section.id,
        version_number=current_max_ver + 1,
        title=section.title,
        payload_json=payload,
        status=ApprovalStatus.PENDING_REVIEW,
        submitted_by=user.id,
        submitted_at=now,
    )
    db.add(revision)

    log_security_event(
        db,
        action="section_submitted_for_review",
        entity_type="course_section",
        entity_id=section.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        after_state={"revision_id": revision.id},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(revision)
    return revision


def review_content_submission(
    db: Session,
    revision_id: int,
    action: str,  # "approve" or "reject"
    feedback: str | None,
    admin_id: int,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> ContentRevision:
    """Admin reviews submitted content (Approve or Reject with mandatory feedback).
    
    Instructors can never self-approve.
    Rejection requires mandatory feedback.
    """
    revision = db.query(ContentRevision).filter(ContentRevision.id == revision_id).first()
    if not revision:
        raise HTTPException(status_code=404, detail="Content revision not found.")

    now = get_utc_now()
    if action == "approve":
        revision.status = ApprovalStatus.APPROVED
        revision.reviewed_by = admin_id
        revision.reviewed_at = now
        revision.published_by = admin_id
        revision.published_at = now
        revision.review_feedback = feedback

        # Apply payload to underlying entity
        if revision.entity_type == "lesson":
            lesson = db.query(CourseLesson).filter(CourseLesson.id == revision.entity_id).first()
            if lesson:
                payload = revision.payload_json
                lesson.title = payload.get("title", lesson.title)
                lesson.slug = payload.get("slug", lesson.slug)
                lesson.description = payload.get("description", lesson.description)
                lesson.learning_objectives = payload.get("learning_objectives", lesson.learning_objectives)
                if "lesson_type" in payload:
                    lesson.lesson_type = LessonType(payload["lesson_type"])
                lesson.video_url = payload.get("video_url", lesson.video_url)
                lesson.video_duration_seconds = payload.get("video_duration_seconds", lesson.video_duration_seconds)
                lesson.resource_metadata = payload.get("resource_metadata", lesson.resource_metadata)
                lesson.is_preview = payload.get("is_preview", lesson.is_preview)
                lesson.sort_order = payload.get("sort_order", lesson.sort_order)
                lesson.approval_status = ApprovalStatus.APPROVED
                lesson.publish_status = PublishStatus.PUBLISHED
                lesson.updated_by = admin_id

        elif revision.entity_type == "section":
            section = db.query(CourseSection).filter(CourseSection.id == revision.entity_id).first()
            if section:
                payload = revision.payload_json
                section.title = payload.get("title", section.title)
                section.description = payload.get("description", section.description)
                section.sort_order = payload.get("sort_order", section.sort_order)
                section.approval_status = ApprovalStatus.APPROVED
                section.publish_status = PublishStatus.PUBLISHED
                section.updated_by = admin_id

        log_security_event(
            db,
            action="content_approved",
            entity_type="content_revision",
            entity_id=revision.id,
            actor_user_id=admin_id,
            actor_role="admin",
            after_state={"target_type": revision.entity_type, "target_id": revision.entity_id},
            ip_address=ip_address,
            user_agent=user_agent,
        )

    elif action == "reject":
        if not feedback or len(feedback.strip()) < 5:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Mandatory rejection feedback (at least 5 characters) is required when rejecting content.",
            )

        revision.status = ApprovalStatus.REJECTED
        revision.reviewed_by = admin_id
        revision.reviewed_at = now
        revision.review_feedback = feedback.strip()

        # Update entity status to REJECTED if it was never previously approved
        if revision.entity_type == "lesson":
            lesson = db.query(CourseLesson).filter(CourseLesson.id == revision.entity_id).first()
            if lesson and lesson.publish_status != PublishStatus.PUBLISHED:
                lesson.approval_status = ApprovalStatus.REJECTED
        elif revision.entity_type == "section":
            section = db.query(CourseSection).filter(CourseSection.id == revision.entity_id).first()
            if section and section.publish_status != PublishStatus.PUBLISHED:
                section.approval_status = ApprovalStatus.REJECTED

        log_security_event(
            db,
            action="content_rejected",
            entity_type="content_revision",
            entity_id=revision.id,
            actor_user_id=admin_id,
            actor_role="admin",
            after_state={"feedback": feedback.strip()},
            ip_address=ip_address,
            user_agent=user_agent,
        )

    db.commit()
    db.refresh(revision)
    return revision


# ============================================================================
# 6. Public Student Catalog (Strict Visibility Control)
# ============================================================================

def get_public_courses_catalog(
    db: Session,
    category_slug: str | None = None,
    level: str | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[dict[str, Any]], int]:
    """Return published courses only. Strictly filters out drafts, unpublished, or archived."""
    query = (
        db.query(Course)
        .options(
            joinedload(Course.category),
            joinedload(Course.instructor_assignments).joinedload(CourseInstructor.instructor).joinedload(User.profile),
        )
        .filter(
            Course.publish_status == PublishStatus.PUBLISHED,
            Course.approval_status == ApprovalStatus.APPROVED,
            Course.deleted_at.is_(None),
        )
    )

    if category_slug and category_slug != "all":
        query = query.join(Course.category).filter(Category.slug == category_slug)

    if level and level != "All Levels":
        query = query.filter(Course.level == CourseLevel(level.lower()))

    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(Course.title.ilike(pattern) | Course.short_description.ilike(pattern))

    total = query.count()
    courses = query.order_by(Course.published_at.desc()).offset((page - 1) * page_size).limit(page_size).all()

    items = []
    for c in courses:
        # Count approved published lessons
        lessons_count = (
            db.query(CourseLesson)
            .filter(
                CourseLesson.course_id == c.id,
                CourseLesson.approval_status == ApprovalStatus.APPROVED,
                CourseLesson.publish_status == PublishStatus.PUBLISHED,
                CourseLesson.deleted_at.is_(None),
            )
            .count()
        )
        instructor_names = [
            a.instructor.profile.full_name
            for a in c.instructor_assignments
            if a.is_active and a.instructor.profile
        ]

        items.append({
            "id": c.id,
            "title": c.title,
            "slug": c.slug,
            "short_description": c.short_description,
            "category_name": c.category.name if c.category else None,
            "thumbnail_path": c.thumbnail_path,
            "level": c.level,
            "language": c.language,
            "duration_label": c.duration_label,
            "price_bdt": float(c.price_bdt),
            "discount_price_bdt": float(c.discount_price_bdt) if c.discount_price_bdt is not None else None,
            "instructor_names": instructor_names,
            "total_lessons_count": lessons_count,
        })

    return items, total


def get_public_course_detail(db: Session, slug: str) -> dict[str, Any]:
    """Retrieve full public course details.
    
    STRICT VISIBILITY RULES:
    1. Course must be published and approved.
    2. Only sections with approval_status == APPROVED and publish_status == PUBLISHED are included.
    3. Only lessons with approval_status == APPROVED and publish_status == PUBLISHED are included.
    4. Full video_url is omitted unless is_preview == True.
    """
    course = (
        db.query(Course)
        .options(
            joinedload(Course.category),
            joinedload(Course.instructor_assignments).joinedload(CourseInstructor.instructor).joinedload(User.profile),
        )
        .filter(
            Course.slug == slug,
            Course.publish_status == PublishStatus.PUBLISHED,
            Course.approval_status == ApprovalStatus.APPROVED,
            Course.deleted_at.is_(None),
        )
        .first()
    )

    if not course:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Course not found or is currently unpublished.",
        )

    # Fetch only approved & published sections
    sections = (
        db.query(CourseSection)
        .filter(
            CourseSection.course_id == course.id,
            CourseSection.approval_status == ApprovalStatus.APPROVED,
            CourseSection.publish_status == PublishStatus.PUBLISHED,
            CourseSection.deleted_at.is_(None),
        )
        .order_by(CourseSection.sort_order.asc())
        .all()
    )

    sections_data = []
    total_lessons = 0
    for sec in sections:
        lessons = (
            db.query(CourseLesson)
            .filter(
                CourseLesson.section_id == sec.id,
                CourseLesson.approval_status == ApprovalStatus.APPROVED,
                CourseLesson.publish_status == PublishStatus.PUBLISHED,
                CourseLesson.deleted_at.is_(None),
            )
            .order_by(CourseLesson.sort_order.asc())
            .all()
        )
        lessons_data = []
        for l in lessons:
            total_lessons += 1
            allow_preview = bool(l.is_preview) or total_lessons == 1
            lessons_data.append({
                "id": l.id,
                "title": l.title,
                "slug": l.slug,
                "description": l.description,
                "learning_objectives": l.learning_objectives,
                "lesson_type": l.lesson_type,
                "video_url": l.video_url if allow_preview else None,  # Only 1st lesson (or marked preview) exposed
                "video_duration_seconds": l.video_duration_seconds,
                "is_preview": allow_preview,
                "sort_order": l.sort_order,
            })

        sections_data.append({
            "id": sec.id,
            "title": sec.title,
            "description": sec.description,
            "sort_order": sec.sort_order,
            "lessons": lessons_data,
        })

    instructors_data = [
        {
            "id": a.instructor.id,
            "name": a.instructor.profile.full_name if a.instructor.profile else "Instructor",
            "headline": a.instructor.profile.headline if a.instructor.profile else None,
            "bio": a.instructor.profile.bio if a.instructor.profile else None,
            "avatar_path": a.instructor.profile.avatar_path if a.instructor.profile else None,
        }
        for a in course.instructor_assignments
        if a.is_active
    ]

    return {
        "id": course.id,
        "title": course.title,
        "slug": course.slug,
        "short_description": course.short_description,
        "description": course.description,
        "category_name": course.category.name if course.category else None,
        "thumbnail_path": course.thumbnail_path,
        "level": course.level,
        "language": course.language,
        "duration_label": course.duration_label,
        "price_bdt": float(course.price_bdt),
        "discount_price_bdt": float(course.discount_price_bdt) if course.discount_price_bdt is not None else None,
        "learning_outcomes": course.learning_outcomes,
        "requirements": course.requirements,
        "what_you_will_learn": course.what_you_will_learn,
        "instructors": instructors_data,
        "sections": sections_data,
        "total_sections": len(sections_data),
        "total_lessons": total_lessons,
    }


def list_admin_courses(
    db: Session,
    page: int = 1,
    page_size: int = 20,
    category_id: int | None = None,
    publish_status: PublishStatus | None = None,
    approval_status: ApprovalStatus | None = None,
    search: str | None = None,
) -> tuple[list[Course], int]:
    """List courses with administrative filtering."""
    query = (
        db.query(Course)
        .options(
            joinedload(Course.category),
            joinedload(Course.instructor_assignments).joinedload(CourseInstructor.instructor).joinedload(User.profile),
        )
        .filter(Course.deleted_at.is_(None))
    )

    if category_id:
        query = query.filter(Course.category_id == category_id)
    if publish_status:
        query = query.filter(Course.publish_status == publish_status)
    if approval_status:
        query = query.filter(Course.approval_status == approval_status)
    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(Course.title.ilike(pattern) | Course.slug.ilike(pattern))

    total = query.count()
    courses = query.order_by(Course.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return courses, total


def list_instructor_courses(
    db: Session,
    instructor_id: int,
    page: int = 1,
    page_size: int = 20,
    search: str | None = None,
) -> tuple[list[Course], int]:
    """Retrieve courses assigned to the instructor."""
    query = (
        db.query(Course)
        .join(CourseInstructor, CourseInstructor.course_id == Course.id)
        .options(
            joinedload(Course.category),
            joinedload(Course.instructor_assignments).joinedload(CourseInstructor.instructor).joinedload(User.profile),
        )
        .filter(
            CourseInstructor.instructor_id == instructor_id,
            CourseInstructor.is_active.is_(True),
            Course.deleted_at.is_(None),
        )
    )

    if search:
        pattern = f"%{search.strip()}%"
        query = query.filter(Course.title.ilike(pattern) | Course.slug.ilike(pattern))

    total = query.count()
    courses = query.order_by(Course.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return courses, total


def reorder_sections(
    db: Session,
    course_id: int,
    items: list[Any],
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> list[CourseSection]:
    """Batch reorder sections within a course."""
    if user.role != UserRole.ADMIN:
        verify_instructor_course_access(db, course_id, user)

    sections_by_id = {
        s.id: s
        for s in db.query(CourseSection)
        .filter(CourseSection.course_id == course_id, CourseSection.deleted_at.is_(None))
        .all()
    }

    updated_sections = []
    now = get_utc_now()
    for item in items:
        sec = sections_by_id.get(item.section_id)
        if not sec:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Section {item.section_id} not found in this course.",
            )
        sec.sort_order = item.sort_order
        sec.updated_at = now
        updated_sections.append(sec)

    db.commit()
    return sorted(updated_sections, key=lambda s: s.sort_order)


def reorder_lessons(
    db: Session,
    course_id: int,
    section_id: int,
    items: list[Any],
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> list[CourseLesson]:
    """Batch reorder lessons within a section."""
    if user.role != UserRole.ADMIN:
        verify_instructor_course_access(db, course_id, user)

    section = (
        db.query(CourseSection)
        .filter(CourseSection.id == section_id, CourseSection.course_id == course_id, CourseSection.deleted_at.is_(None))
        .first()
    )
    if not section:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Section not found in this course.",
        )

    lessons_by_id = {
        l.id: l
        for l in db.query(CourseLesson)
        .filter(CourseLesson.section_id == section_id, CourseLesson.deleted_at.is_(None))
        .all()
    }

    updated_lessons = []
    now = get_utc_now()
    for item in items:
        les = lessons_by_id.get(item.lesson_id)
        if not les:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Lesson {item.lesson_id} not found in this section.",
            )
        les.sort_order = item.sort_order
        les.updated_at = now
        updated_lessons.append(les)

    db.commit()
    return sorted(updated_lessons, key=lambda l: l.sort_order)


def list_content_revisions(
    db: Session,
    status: ApprovalStatus | None = None,
    entity_type: str | None = None,
    course_id: int | None = None,
    submitted_by: int | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[ContentRevision], int]:
    """Query content moderation queue / revisions."""
    query = (
        db.query(ContentRevision)
        .options(
            joinedload(ContentRevision.course),
            joinedload(ContentRevision.author).joinedload(User.profile),
            joinedload(ContentRevision.reviewer).joinedload(User.profile),
        )
    )

    if status:
        query = query.filter(ContentRevision.status == status)
    if entity_type:
        query = query.filter(ContentRevision.entity_type == entity_type)
    if course_id:
        query = query.filter(ContentRevision.course_id == course_id)
    if submitted_by:
        query = query.filter(ContentRevision.submitted_by == submitted_by)

    total = query.count()
    revisions = query.order_by(ContentRevision.created_at.desc()).offset((page - 1) * page_size).limit(page_size).all()
    return revisions, total


def build_course_response(course: Course) -> CourseResponse:
    """Format Course model into CourseResponse schema."""
    category_name = course.category.name if course.category else None

    instructors: list[CourseInstructorResponse] = []
    if course.instructor_assignments:
        for a in course.instructor_assignments:
            if a.is_active and a.instructor:
                instructors.append(
                    CourseInstructorResponse(
                        id=a.id,
                        course_id=a.course_id,
                        instructor_id=a.instructor_id,
                        instructor_name=a.instructor.profile.full_name if a.instructor.profile else a.instructor.email,
                        instructor_email=a.instructor.email,
                        instructor_code=a.instructor.public_code,
                        can_edit_curriculum=a.can_edit_curriculum,
                        can_manage_live_classes=a.can_manage_live_classes,
                        can_upload_recordings=a.can_upload_recordings,
                        can_grade_assessments=a.can_grade_assessments,
                        can_manage_attendance=a.can_manage_attendance,
                        is_active=a.is_active,
                        assigned_at=a.assigned_at,
                        revoked_at=a.revoked_at,
                    )
                )

    sections_count = len([s for s in (course.sections or []) if s.deleted_at is None])
    lessons_count = len([l for l in (course.lessons or []) if l.deleted_at is None])

    return CourseResponse(
        id=course.id,
        category_id=course.category_id,
        category_name=category_name,
        created_by_admin_id=course.created_by_admin_id,
        title=course.title,
        slug=course.slug,
        short_description=course.short_description,
        description=course.description,
        thumbnail_path=course.thumbnail_path,
        level=course.level,
        language=course.language,
        duration_label=course.duration_label,
        price_bdt=float(course.price_bdt),
        discount_price_bdt=float(course.discount_price_bdt) if course.discount_price_bdt is not None else None,
        learning_outcomes=course.learning_outcomes,
        requirements=course.requirements,
        what_you_will_learn=course.what_you_will_learn,
        approval_status=course.approval_status,
        publish_status=course.publish_status,
        published_at=course.published_at,
        sections_count=sections_count,
        lessons_count=lessons_count,
        assigned_instructors=instructors,
        created_at=course.created_at,
        updated_at=course.updated_at,
    )


def build_course_detail_response(course: Course) -> CourseDetailResponse:
    """Format Course model into CourseDetailResponse with full sections and lessons."""
    base = build_course_response(course)

    sections_data: list[SectionDetailResponse] = []
    active_sections = sorted(
        [s for s in (course.sections or []) if s.deleted_at is None],
        key=lambda s: s.sort_order,
    )
    for sec in active_sections:
        active_lessons = sorted(
            [l for l in (sec.lessons or []) if l.deleted_at is None],
            key=lambda l: l.sort_order,
        )
        lessons_resp = [
            LessonResponse.model_validate(l) for l in active_lessons
        ]
        sections_data.append(
            SectionDetailResponse(
                id=sec.id,
                course_id=sec.course_id,
                title=sec.title,
                description=sec.description,
                sort_order=sec.sort_order,
                approval_status=sec.approval_status,
                publish_status=sec.publish_status,
                created_by=sec.created_by,
                lessons_count=len(lessons_resp),
                created_at=sec.created_at,
                updated_at=sec.updated_at,
                lessons=lessons_resp,
            )
        )

    dump = base.model_dump()
    dump["sections"] = sections_data
    return CourseDetailResponse(**dump)


def build_revision_response(rev: ContentRevision) -> ContentRevisionResponse:
    """Format ContentRevision into ContentRevisionResponse."""
    submitted_name = None
    if rev.author and rev.author.profile:
        submitted_name = rev.author.profile.full_name
    elif rev.author:
        submitted_name = rev.author.email

    reviewed_name = None
    if rev.reviewer and rev.reviewer.profile:
        reviewed_name = rev.reviewer.profile.full_name
    elif rev.reviewer:
        reviewed_name = rev.reviewer.email

    course_title = rev.course.title if rev.course else None

    return ContentRevisionResponse(
        id=rev.id,
        course_id=rev.course_id,
        course_title=course_title,
        entity_type=rev.entity_type,
        entity_id=rev.entity_id,
        version_number=rev.version_number,
        title=rev.title,
        payload_json=rev.payload_json or {},
        status=rev.status,
        submitted_by=rev.submitted_by,
        submitted_by_name=submitted_name,
        submitted_at=rev.submitted_at,
        reviewed_by=rev.reviewed_by,
        reviewed_by_name=reviewed_name,
        reviewed_at=rev.reviewed_at,
        review_feedback=rev.review_feedback,
        published_at=rev.published_at,
        created_at=rev.created_at,
    )


