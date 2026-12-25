"""Pydantic schemas for Live Classes, Attendance Records & Class Recordings (Phase 6)."""

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.models.course import ApprovalStatus, PublishStatus
from app.models.live_class import AttendanceStatus, ClassStatus


# ============================================================================
# Live Class Schemas
# ============================================================================

class LiveClassBase(BaseModel):
    title: str = Field(..., min_length=3, max_length=255, examples=["Masterclass: High-Performance Database Indexing"])
    description: str | None = Field(default=None, examples=["Deep dive into B-Tree indexes, query optimization, and slow query analysis."])
    scheduled_start_at: datetime
    scheduled_end_at: datetime
    meeting_provider: str = Field(default="google_meet", max_length=50)
    meeting_url: str = Field(..., max_length=500, examples=["https://meet.google.com/xyz-uvwx-rst"])
    section_id: int | None = None


class LiveClassCreate(LiveClassBase):
    instructor_id: int | None = None


class LiveClassUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    scheduled_start_at: datetime | None = None
    scheduled_end_at: datetime | None = None
    meeting_provider: str | None = None
    meeting_url: str | None = None
    section_id: int | None = None
    instructor_id: int | None = None
    status: ClassStatus | None = None


class LiveClassResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    course_title: str | None = None
    instructor_id: int
    instructor_name: str | None = None
    section_id: int | None = None
    section_title: str | None = None
    title: str
    description: str | None = None
    scheduled_start_at: datetime
    scheduled_end_at: datetime
    meeting_provider: str
    meeting_url: str
    status: ClassStatus
    created_at: datetime
    has_attended: bool = False
    my_attendance_status: AttendanceStatus | None = None


class LiveClassJoinResponse(BaseModel):
    """Returned when an enrolled student joins a scheduled or ongoing live session."""

    live_class_id: int
    meeting_url: str
    status: ClassStatus
    join_time: datetime
    attendance_marked: bool
    attendance_status: AttendanceStatus | None = None


# ============================================================================
# Class Recording Schemas
# ============================================================================

class ClassRecordingBase(BaseModel):
    title: str = Field(..., min_length=3, max_length=255, examples=["Session 12 Recording: Redux Toolkit State Management"])
    description: str | None = None
    video_url: str = Field(..., max_length=500, examples=["https://storage.shikhbeshobai.com/recordings/session-12.mp4"])
    duration_seconds: int = Field(default=0, ge=0)
    file_size_bytes: int | None = None
    live_class_id: int | None = None
    section_id: int | None = None
    is_available: bool = True


class ClassRecordingCreate(ClassRecordingBase):
    pass


class ClassRecordingUpdate(BaseModel):
    title: str | None = None
    description: str | None = None
    video_url: str | None = None
    duration_seconds: int | None = None
    file_size_bytes: int | None = None
    live_class_id: int | None = None
    section_id: int | None = None
    is_available: bool | None = None
    approval_status: ApprovalStatus | None = None
    publish_status: PublishStatus | None = None


class ClassRecordingResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    course_id: int
    live_class_id: int | None = None
    section_id: int | None = None
    title: str
    description: str | None = None
    video_url: str
    duration_seconds: int
    file_size_bytes: int | None = None
    is_available: bool
    approval_status: ApprovalStatus
    publish_status: PublishStatus
    uploaded_by: int
    uploader_name: str | None = None
    created_at: datetime


# ============================================================================
# Attendance Schemas
# ============================================================================

class AttendanceItemCreate(BaseModel):
    student_id: int
    status: AttendanceStatus = AttendanceStatus.PRESENT
    remarks: str | None = None


class BatchAttendanceMarkRequest(BaseModel):
    records: list[AttendanceItemCreate] = Field(..., min_length=1)


class AttendanceRecordResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    live_class_id: int
    class_title: str | None = None
    course_id: int
    student_id: int
    student_name: str | None = None
    student_email: str | None = None
    status: AttendanceStatus
    join_time: datetime | None = None
    marked_by: int | None = None
    marker_name: str | None = None
    marked_at: datetime
    remarks: str | None = None


class StudentAttendanceSummaryResponse(BaseModel):
    """Cumulative student attendance metrics and session logs."""

    course_id: int
    course_title: str | None = None
    student_id: int
    student_name: str | None = None
    total_classes: int
    attended_count: int
    present_count: int
    late_count: int
    absent_count: int
    excused_count: int
    attendance_percentage: float
    records: list[AttendanceRecordResponse] = []


class ClassAttendanceRosterResponse(BaseModel):
    """Faculty attendance roster for a specific live class."""

    live_class_id: int
    class_title: str
    course_id: int
    total_enrolled: int
    present_count: int
    absent_count: int
    late_count: int
    excused_count: int
    roster: list[AttendanceRecordResponse] = []
