"""Domain service for Live Classes, Attendance Records & Class Recordings (Phase 6).

Enforces:
- Scheduled Google Meet live classes tied to specific courses and instructors.
- Live class lifecycle state machine (scheduled -> live -> completed / cancelled).
- Student attendance tracking (present, absent, late, excused).
- Self-service join tracking: automatically marks student present upon entering live class.
- Manual class recordings library with duration metadata and gated student access.
- Role-based authorization: assigned instructors and admins only.
"""

from datetime import datetime, timezone
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.models.course import ApprovalStatus, Course, CourseInstructor, CourseSection, PublishStatus
from app.models.enrollment import Enrollment, EnrollmentStatus
from app.models.live_class import AttendanceRecord, AttendanceStatus, ClassRecording, ClassStatus, LiveClass
from app.models.user import User, UserProfile, UserRole
from app.schemas.live_class import (
    AttendanceItemCreate,
    AttendanceRecordResponse,
    BatchAttendanceMarkRequest,
    ClassAttendanceRosterResponse,
    ClassRecordingCreate,
    ClassRecordingResponse,
    ClassRecordingUpdate,
    LiveClassCreate,
    LiveClassJoinResponse,
    LiveClassResponse,
    LiveClassUpdate,
    StudentAttendanceSummaryResponse,
)
from app.services.audit import log_security_event
from app.services.course import verify_instructor_course_access
from app.services.enrollment import verify_student_course_access


def get_utc_now() -> datetime:
    """Return naive UTC timestamp matching MySQL DateTime column format."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


# ============================================================================
# 1. Instructor & Admin Live Class Management
# ============================================================================

def create_live_class(
    db: Session,
    course_id: int,
    data: LiveClassCreate,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> LiveClass:
    """Schedule a new live class with Google Meet link."""
    verify_instructor_course_access(db, course_id, user)

    course = db.query(Course).filter(Course.id == course_id, Course.deleted_at.is_(None)).first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found.")

    if data.scheduled_end_at <= data.scheduled_start_at:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Scheduled end time must be after scheduled start time.",
        )

    if data.section_id:
        sec = db.query(CourseSection).filter(
            CourseSection.id == data.section_id,
            CourseSection.course_id == course_id,
            CourseSection.deleted_at.is_(None),
        ).first()
        if not sec:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid section ID for this course.")

    instructor_id = user.id
    if user.role == UserRole.ADMIN and data.instructor_id:
        instructor_id = data.instructor_id

    live_class = LiveClass(
        course_id=course_id,
        instructor_id=instructor_id,
        section_id=data.section_id,
        title=data.title.strip(),
        description=data.description,
        scheduled_start_at=data.scheduled_start_at,
        scheduled_end_at=data.scheduled_end_at,
        meeting_provider=data.meeting_provider,
        meeting_url=data.meeting_url.strip(),
        status=ClassStatus.SCHEDULED,
        created_by=user.id,
    )
    db.add(live_class)
    db.flush()

    log_security_event(
        db,
        action="live_class_created",
        entity_type="live_class",
        entity_id=live_class.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        after_state={"title": live_class.title, "course_id": course_id},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(live_class)
    return live_class


def update_live_class(
    db: Session,
    live_class_id: int,
    data: LiveClassUpdate,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> LiveClass:
    """Update live class scheduling details, meeting link, or status."""
    live_class = db.query(LiveClass).filter(
        LiveClass.id == live_class_id, LiveClass.deleted_at.is_(None)
    ).first()
    if not live_class:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Live class not found.")

    verify_instructor_course_access(db, live_class.course_id, user)

    if data.title is not None:
        live_class.title = data.title.strip()
    if data.description is not None:
        live_class.description = data.description
    if data.scheduled_start_at is not None:
        live_class.scheduled_start_at = data.scheduled_start_at
    if data.scheduled_end_at is not None:
        live_class.scheduled_end_at = data.scheduled_end_at
    if data.meeting_provider is not None:
        live_class.meeting_provider = data.meeting_provider
    if data.meeting_url is not None:
        live_class.meeting_url = data.meeting_url.strip()
    if data.section_id is not None:
        live_class.section_id = data.section_id
    if data.status is not None:
        live_class.status = data.status
    if data.instructor_id is not None and user.role == UserRole.ADMIN:
        live_class.instructor_id = data.instructor_id

    log_security_event(
        db,
        action="live_class_updated",
        entity_type="live_class",
        entity_id=live_class.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(live_class)
    return live_class


def delete_live_class(
    db: Session,
    live_class_id: int,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> None:
    """Soft delete a scheduled live class."""
    live_class = db.query(LiveClass).filter(
        LiveClass.id == live_class_id, LiveClass.deleted_at.is_(None)
    ).first()
    if not live_class:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Live class not found.")

    verify_instructor_course_access(db, live_class.course_id, user)

    live_class.deleted_at = get_utc_now()
    live_class.status = ClassStatus.CANCELLED

    log_security_event(
        db,
        action="live_class_deleted",
        entity_type="live_class",
        entity_id=live_class.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()


def list_instructor_live_classes(
    db: Session, course_id: int, user: User
) -> list[LiveClassResponse]:
    """List all scheduled and completed live classes for course instructors."""
    verify_instructor_course_access(db, course_id, user)

    classes = (
        db.query(LiveClass)
        .options(
            joinedload(LiveClass.course),
            joinedload(LiveClass.instructor).joinedload(User.profile),
            joinedload(LiveClass.section),
        )
        .filter(LiveClass.course_id == course_id, LiveClass.deleted_at.is_(None))
        .order_by(LiveClass.scheduled_start_at.desc())
        .all()
    )

    results = []
    for c in classes:
        inst_name = c.instructor.profile.full_name if c.instructor and c.instructor.profile else (
            c.instructor.email if c.instructor else "Instructor"
        )
        results.append(
            LiveClassResponse(
                id=c.id,
                course_id=c.course_id,
                course_title=c.course.title if c.course else None,
                instructor_id=c.instructor_id,
                instructor_name=inst_name,
                section_id=c.section_id,
                section_title=c.section.title if c.section else None,
                title=c.title,
                description=c.description,
                scheduled_start_at=c.scheduled_start_at,
                scheduled_end_at=c.scheduled_end_at,
                meeting_provider=c.meeting_provider,
                meeting_url=c.meeting_url,
                status=c.status,
                created_at=c.created_at,
                has_attended=False,
                my_attendance_status=None,
            )
        )
    return results


# ============================================================================
# 2. Student Live Class Access & Join Tracking
# ============================================================================

def list_student_live_classes(
    db: Session, course_slug: str, user: User
) -> list[LiveClassResponse]:
    """List active live classes for an enrolled student, attaching attendance state."""
    course = db.query(Course).filter(Course.slug == course_slug, Course.deleted_at.is_(None)).first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found.")

    verify_student_course_access(db, user, course.id)

    classes = (
        db.query(LiveClass)
        .options(
            joinedload(LiveClass.course),
            joinedload(LiveClass.instructor).joinedload(User.profile),
            joinedload(LiveClass.section),
        )
        .filter(LiveClass.course_id == course.id, LiveClass.deleted_at.is_(None))
        .order_by(LiveClass.scheduled_start_at.asc())
        .all()
    )

    # Get student's attendance records in this course
    attendance_map = {
        att.live_class_id: att
        for att in db.query(AttendanceRecord)
        .filter(AttendanceRecord.course_id == course.id, AttendanceRecord.student_id == user.id)
        .all()
    }

    results = []
    for c in classes:
        inst_name = c.instructor.profile.full_name if c.instructor and c.instructor.profile else (
            c.instructor.email if c.instructor else "Instructor"
        )
        att = attendance_map.get(c.id)
        results.append(
            LiveClassResponse(
                id=c.id,
                course_id=c.course_id,
                course_title=c.course.title if c.course else None,
                instructor_id=c.instructor_id,
                instructor_name=inst_name,
                section_id=c.section_id,
                section_title=c.section.title if c.section else None,
                title=c.title,
                description=c.description,
                scheduled_start_at=c.scheduled_start_at,
                scheduled_end_at=c.scheduled_end_at,
                meeting_provider=c.meeting_provider,
                meeting_url=c.meeting_url,
                status=c.status,
                created_at=c.created_at,
                has_attended=att is not None and att.status in [AttendanceStatus.PRESENT, AttendanceStatus.LATE],
                my_attendance_status=att.status if att else None,
            )
        )
    return results


def join_live_class(db: Session, live_class_id: int, user: User) -> LiveClassJoinResponse:
    """Allow enrolled student to join live class and automatically record attendance."""
    live_class = db.query(LiveClass).filter(
        LiveClass.id == live_class_id, LiveClass.deleted_at.is_(None)
    ).first()
    if not live_class:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Live class not found.")

    verify_student_course_access(db, user, live_class.course_id)

    if live_class.status == ClassStatus.CANCELLED:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="This live class has been cancelled.")

    now = get_utc_now()

    # Automatically record student attendance if not already marked
    existing_att = (
        db.query(AttendanceRecord)
        .filter(
            AttendanceRecord.live_class_id == live_class.id,
            AttendanceRecord.student_id == user.id,
        )
        .first()
    )

    curr_status = AttendanceStatus.PRESENT
    if not existing_att:
        # Determine whether entry is on-time or late (e.g. >15 min after scheduled start)
        att_status = AttendanceStatus.PRESENT
        if (now - live_class.scheduled_start_at).total_seconds() > 900:
            att_status = AttendanceStatus.LATE
        curr_status = att_status

        new_att = AttendanceRecord(
            live_class_id=live_class.id,
            course_id=live_class.course_id,
            student_id=user.id,
            status=att_status,
            join_time=now,
            marked_by=user.id,
            marked_at=now,
            remarks="Joined via student portal",
        )
        db.add(new_att)
        db.commit()
    else:
        curr_status = existing_att.status
        if existing_att.join_time is None:
            existing_att.join_time = now
            db.commit()

    return LiveClassJoinResponse(
        live_class_id=live_class.id,
        meeting_url=live_class.meeting_url,
        status=live_class.status,
        join_time=now,
        attendance_marked=True,
        attendance_status=curr_status,
    )


# ============================================================================
# 3. Class Recordings Management
# ============================================================================

def create_class_recording(
    db: Session,
    course_id: int,
    data: ClassRecordingCreate,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> ClassRecording:
    """Upload and attach a live session recording to a course."""
    verify_instructor_course_access(db, course_id, user)

    course = db.query(Course).filter(Course.id == course_id, Course.deleted_at.is_(None)).first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found.")

    approval_status = ApprovalStatus.APPROVED if user.role == UserRole.ADMIN else ApprovalStatus.DRAFT
    publish_status = PublishStatus.PUBLISHED if user.role == UserRole.ADMIN else PublishStatus.UNPUBLISHED

    recording = ClassRecording(
        course_id=course_id,
        live_class_id=data.live_class_id,
        section_id=data.section_id,
        title=data.title.strip(),
        description=data.description,
        video_url=data.video_url.strip(),
        duration_seconds=data.duration_seconds,
        file_size_bytes=data.file_size_bytes,
        is_available=data.is_available,
        approval_status=approval_status,
        publish_status=publish_status,
        uploaded_by=user.id,
    )
    db.add(recording)
    db.flush()

    log_security_event(
        db,
        action="class_recording_uploaded",
        entity_type="class_recording",
        entity_id=recording.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        after_state={"title": recording.title, "course_id": course_id},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(recording)
    return recording


def update_class_recording(
    db: Session,
    recording_id: int,
    data: ClassRecordingUpdate,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> ClassRecording:
    """Update recording metadata, video URL, or availability."""
    rec = db.query(ClassRecording).filter(
        ClassRecording.id == recording_id, ClassRecording.deleted_at.is_(None)
    ).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recording not found.")

    verify_instructor_course_access(db, rec.course_id, user)

    if data.title is not None:
        rec.title = data.title.strip()
    if data.description is not None:
        rec.description = data.description
    if data.video_url is not None:
        rec.video_url = data.video_url.strip()
    if data.duration_seconds is not None:
        rec.duration_seconds = data.duration_seconds
    if data.file_size_bytes is not None:
        rec.file_size_bytes = data.file_size_bytes
    if data.live_class_id is not None:
        rec.live_class_id = data.live_class_id
    if data.section_id is not None:
        rec.section_id = data.section_id
    if data.is_available is not None:
        rec.is_available = data.is_available

    if user.role == UserRole.ADMIN:
        if data.approval_status is not None:
            rec.approval_status = data.approval_status
        if data.publish_status is not None:
            rec.publish_status = data.publish_status

    log_security_event(
        db,
        action="class_recording_updated",
        entity_type="class_recording",
        entity_id=rec.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()
    db.refresh(rec)
    return rec


def delete_class_recording(
    db: Session,
    recording_id: int,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> None:
    """Soft delete a class recording."""
    rec = db.query(ClassRecording).filter(
        ClassRecording.id == recording_id, ClassRecording.deleted_at.is_(None)
    ).first()
    if not rec:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Recording not found.")

    verify_instructor_course_access(db, rec.course_id, user)

    rec.deleted_at = get_utc_now()
    rec.is_available = False

    log_security_event(
        db,
        action="class_recording_deleted",
        entity_type="class_recording",
        entity_id=rec.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()


def list_course_recordings_student(
    db: Session, course_slug: str, user: User
) -> list[ClassRecordingResponse]:
    """List approved & published recordings available to enrolled students."""
    course = db.query(Course).filter(Course.slug == course_slug, Course.deleted_at.is_(None)).first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found.")

    verify_student_course_access(db, user, course.id)

    recordings = (
        db.query(ClassRecording)
        .options(joinedload(ClassRecording.uploader).joinedload(User.profile))
        .filter(
            ClassRecording.course_id == course.id,
            ClassRecording.approval_status == ApprovalStatus.APPROVED,
            ClassRecording.publish_status == PublishStatus.PUBLISHED,
            ClassRecording.is_available.is_(True),
            ClassRecording.deleted_at.is_(None),
        )
        .order_by(ClassRecording.id.desc())
        .all()
    )

    results = []
    for r in recordings:
        u_name = r.uploader.profile.full_name if r.uploader and r.uploader.profile else (
            r.uploader.email if r.uploader else "Faculty"
        )
        results.append(
            ClassRecordingResponse(
                id=r.id,
                course_id=r.course_id,
                live_class_id=r.live_class_id,
                section_id=r.section_id,
                title=r.title,
                description=r.description,
                video_url=r.video_url,
                duration_seconds=r.duration_seconds,
                file_size_bytes=r.file_size_bytes,
                is_available=r.is_available,
                approval_status=r.approval_status,
                publish_status=r.publish_status,
                uploaded_by=r.uploaded_by,
                uploader_name=u_name,
                created_at=r.created_at,
            )
        )
    return results


def list_course_recordings_instructor(
    db: Session, course_id: int, user: User
) -> list[ClassRecordingResponse]:
    """List all recordings in workspace for faculty review."""
    verify_instructor_course_access(db, course_id, user)

    recordings = (
        db.query(ClassRecording)
        .options(joinedload(ClassRecording.uploader).joinedload(User.profile))
        .filter(ClassRecording.course_id == course_id, ClassRecording.deleted_at.is_(None))
        .order_by(ClassRecording.id.desc())
        .all()
    )

    results = []
    for r in recordings:
        u_name = r.uploader.profile.full_name if r.uploader and r.uploader.profile else (
            r.uploader.email if r.uploader else "Faculty"
        )
        results.append(
            ClassRecordingResponse(
                id=r.id,
                course_id=r.course_id,
                live_class_id=r.live_class_id,
                section_id=r.section_id,
                title=r.title,
                description=r.description,
                video_url=r.video_url,
                duration_seconds=r.duration_seconds,
                file_size_bytes=r.file_size_bytes,
                is_available=r.is_available,
                approval_status=r.approval_status,
                publish_status=r.publish_status,
                uploaded_by=r.uploaded_by,
                uploader_name=u_name,
                created_at=r.created_at,
            )
        )
    return results


# ============================================================================
# 4. Attendance Management & Analytics
# ============================================================================

def mark_batch_attendance(
    db: Session,
    live_class_id: int,
    data: BatchAttendanceMarkRequest,
    user: User,
    ip_address: str | None = None,
    user_agent: str | None = None,
) -> list[AttendanceRecordResponse]:
    """Mark attendance status for multiple students in a live class session."""
    live_class = db.query(LiveClass).filter(
        LiveClass.id == live_class_id, LiveClass.deleted_at.is_(None)
    ).first()
    if not live_class:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Live class not found.")

    verify_instructor_course_access(db, live_class.course_id, user)

    now = get_utc_now()
    updated_records = []

    for item in data.records:
        rec = (
            db.query(AttendanceRecord)
            .filter(
                AttendanceRecord.live_class_id == live_class.id,
                AttendanceRecord.student_id == item.student_id,
            )
            .first()
        )

        if rec:
            rec.status = item.status
            rec.remarks = item.remarks
            rec.marked_by = user.id
            rec.marked_at = now
        else:
            rec = AttendanceRecord(
                live_class_id=live_class.id,
                course_id=live_class.course_id,
                student_id=item.student_id,
                status=item.status,
                marked_by=user.id,
                marked_at=now,
                remarks=item.remarks,
            )
            db.add(rec)
        updated_records.append(rec)

    log_security_event(
        db,
        action="attendance_batch_marked",
        entity_type="live_class",
        entity_id=live_class.id,
        actor_user_id=user.id,
        actor_role=user.role.value,
        after_state={"records_count": len(data.records)},
        ip_address=ip_address,
        user_agent=user_agent,
    )
    db.commit()

    return get_class_attendance_roster(db, live_class_id, user).roster


def get_class_attendance_roster(
    db: Session, live_class_id: int, user: User
) -> ClassAttendanceRosterResponse:
    """Retrieve full attendance roster and counts for a specific live session."""
    live_class = db.query(LiveClass).filter(
        LiveClass.id == live_class_id, LiveClass.deleted_at.is_(None)
    ).first()
    if not live_class:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Live class not found.")

    verify_instructor_course_access(db, live_class.course_id, user)

    total_enrolled = (
        db.query(func.count(Enrollment.id))
        .filter(Enrollment.course_id == live_class.course_id, Enrollment.status == EnrollmentStatus.ACTIVE)
        .scalar()
        or 0
    )

    records = (
        db.query(AttendanceRecord)
        .options(
            joinedload(AttendanceRecord.student).joinedload(User.profile),
            joinedload(AttendanceRecord.marker).joinedload(User.profile),
        )
        .filter(AttendanceRecord.live_class_id == live_class.id)
        .all()
    )

    roster = []
    p_cnt = l_cnt = a_cnt = e_cnt = 0
    for r in records:
        if r.status == AttendanceStatus.PRESENT:
            p_cnt += 1
        elif r.status == AttendanceStatus.LATE:
            l_cnt += 1
        elif r.status == AttendanceStatus.ABSENT:
            a_cnt += 1
        elif r.status == AttendanceStatus.EXCUSED:
            e_cnt += 1

        s_name = r.student.profile.full_name if r.student and r.student.profile else (
            r.student.email if r.student else "Student"
        )
        m_name = r.marker.profile.full_name if r.marker and r.marker.profile else (
            r.marker.email if r.marker else None
        )
        roster.append(
            AttendanceRecordResponse(
                id=r.id,
                live_class_id=r.live_class_id,
                class_title=live_class.title,
                course_id=r.course_id,
                student_id=r.student_id,
                student_name=s_name,
                student_email=r.student.email if r.student else None,
                status=r.status,
                join_time=r.join_time,
                marked_by=r.marked_by,
                marker_name=m_name,
                marked_at=r.marked_at,
                remarks=r.remarks,
            )
        )

    return ClassAttendanceRosterResponse(
        live_class_id=live_class.id,
        class_title=live_class.title,
        course_id=live_class.course_id,
        total_enrolled=total_enrolled,
        present_count=p_cnt,
        absent_count=a_cnt,
        late_count=l_cnt,
        excused_count=e_cnt,
        roster=roster,
    )


def get_student_attendance_summary(
    db: Session, course_slug: str, user: User
) -> StudentAttendanceSummaryResponse:
    """Retrieve personal attendance analytics and class log for an enrolled student."""
    course = db.query(Course).filter(Course.slug == course_slug, Course.deleted_at.is_(None)).first()
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Course not found.")

    verify_student_course_access(db, user, course.id)

    total_classes = (
        db.query(func.count(LiveClass.id))
        .filter(LiveClass.course_id == course.id, LiveClass.deleted_at.is_(None))
        .scalar()
        or 0
    )

    records = (
        db.query(AttendanceRecord)
        .options(
            joinedload(AttendanceRecord.live_class),
            joinedload(AttendanceRecord.marker).joinedload(User.profile),
        )
        .filter(AttendanceRecord.course_id == course.id, AttendanceRecord.student_id == user.id)
        .order_by(AttendanceRecord.marked_at.desc())
        .all()
    )

    p_cnt = l_cnt = a_cnt = e_cnt = 0
    res_records = []
    for r in records:
        if r.status == AttendanceStatus.PRESENT:
            p_cnt += 1
        elif r.status == AttendanceStatus.LATE:
            l_cnt += 1
        elif r.status == AttendanceStatus.ABSENT:
            a_cnt += 1
        elif r.status == AttendanceStatus.EXCUSED:
            e_cnt += 1

        m_name = r.marker.profile.full_name if r.marker and r.marker.profile else (
            r.marker.email if r.marker else None
        )
        res_records.append(
            AttendanceRecordResponse(
                id=r.id,
                live_class_id=r.live_class_id,
                class_title=r.live_class.title if r.live_class else None,
                course_id=r.course_id,
                student_id=r.student_id,
                student_name=user.profile.full_name if user.profile else user.email,
                student_email=user.email,
                status=r.status,
                join_time=r.join_time,
                marked_by=r.marked_by,
                marker_name=m_name,
                marked_at=r.marked_at,
                remarks=r.remarks,
            )
        )

    attended_count = p_cnt + l_cnt
    attendance_pct = round((attended_count / total_classes) * 100, 2) if total_classes > 0 else 0.0

    return StudentAttendanceSummaryResponse(
        course_id=course.id,
        course_title=course.title,
        student_id=user.id,
        student_name=user.profile.full_name if user.profile else user.email,
        total_classes=total_classes,
        attended_count=attended_count,
        present_count=p_cnt,
        late_count=l_cnt,
        absent_count=a_cnt,
        excused_count=e_cnt,
        attendance_percentage=attendance_pct,
        records=res_records,
    )
