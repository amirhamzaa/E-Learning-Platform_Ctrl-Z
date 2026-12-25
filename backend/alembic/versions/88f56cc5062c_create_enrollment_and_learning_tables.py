"""create_enrollment_and_learning_tables

Revision ID: 88f56cc5062c
Revises: d79f9650f27d
Create Date: 2026-11-19 08:10:01.700151
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '88f56cc5062c'
down_revision: Union[str, Sequence[str], None] = 'd79f9650f27d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. Enrollments Table
    op.create_table(
        'enrollments',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('student_id', sa.BigInteger(), nullable=False),
        sa.Column('course_id', sa.BigInteger(), nullable=False),
        sa.Column('payment_id', sa.BigInteger(), nullable=True),
        sa.Column('access_source', sa.Enum('payment', 'admin_grant', 'free_enrollment', name='accesssource'), nullable=False),
        sa.Column('status', sa.Enum('active', 'revoked', 'completed', 'refunded', name='enrollmentstatus'), nullable=False),
        sa.Column('progress_percent', sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column('last_lesson_id', sa.BigInteger(), nullable=True),
        sa.Column('enrolled_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['course_id'], ['courses.id'], name=op.f('fk_enrollments_course_id_courses'), ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['last_lesson_id'], ['course_lessons.id'], name=op.f('fk_enrollments_last_lesson_id_course_lessons'), ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['student_id'], ['users.id'], name=op.f('fk_enrollments_student_id_users'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_enrollments')),
        sa.UniqueConstraint('student_id', 'course_id', name='uq_student_course_enrollment')
    )
    op.create_index(op.f('ix_enrollments_access_source'), 'enrollments', ['access_source'], unique=False)
    op.create_index(op.f('ix_enrollments_course_id'), 'enrollments', ['course_id'], unique=False)
    op.create_index('ix_enrollments_course_status', 'enrollments', ['course_id', 'status'], unique=False)
    op.create_index(op.f('ix_enrollments_payment_id'), 'enrollments', ['payment_id'], unique=False)
    op.create_index(op.f('ix_enrollments_status'), 'enrollments', ['status'], unique=False)
    op.create_index(op.f('ix_enrollments_student_id'), 'enrollments', ['student_id'], unique=False)
    op.create_index('ix_enrollments_student_status', 'enrollments', ['student_id', 'status'], unique=False)

    # 2. Lesson Materials Table
    op.create_table(
        'lesson_materials',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('lesson_id', sa.BigInteger(), nullable=False),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('file_path', sa.String(length=500), nullable=False),
        sa.Column('mime_type', sa.String(length=100), nullable=True),
        sa.Column('file_size_bytes', sa.BigInteger(), nullable=True),
        sa.Column('approval_status', sa.Enum('draft', 'pending_review', 'approved', 'rejected', name='approvalstatus'), nullable=False),
        sa.Column('publish_status', sa.Enum('unpublished', 'published', 'archived', name='publishstatus'), nullable=False),
        sa.Column('uploaded_by', sa.BigInteger(), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['lesson_id'], ['course_lessons.id'], name=op.f('fk_lesson_materials_lesson_id_course_lessons'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['uploaded_by'], ['users.id'], name=op.f('fk_lesson_materials_uploaded_by_users'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_lesson_materials'))
    )
    op.create_index(op.f('ix_lesson_materials_approval_status'), 'lesson_materials', ['approval_status'], unique=False)
    op.create_index(op.f('ix_lesson_materials_lesson_id'), 'lesson_materials', ['lesson_id'], unique=False)
    op.create_index(op.f('ix_lesson_materials_publish_status'), 'lesson_materials', ['publish_status'], unique=False)
    op.create_index('ix_materials_lesson_pub', 'lesson_materials', ['lesson_id', 'approval_status', 'publish_status'], unique=False)

    # 3. Lesson Progress Table
    op.create_table(
        'lesson_progress',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('enrollment_id', sa.BigInteger(), nullable=False),
        sa.Column('lesson_id', sa.BigInteger(), nullable=False),
        sa.Column('watched_seconds', sa.Integer(), nullable=False),
        sa.Column('is_completed', sa.Boolean(), nullable=False),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.Column('last_watched_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['enrollment_id'], ['enrollments.id'], name=op.f('fk_lesson_progress_enrollment_id_enrollments'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['lesson_id'], ['course_lessons.id'], name=op.f('fk_lesson_progress_lesson_id_course_lessons'), ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_lesson_progress')),
        sa.UniqueConstraint('enrollment_id', 'lesson_id', name='uq_enrollment_lesson_progress')
    )
    op.create_index('ix_lesson_progress_enrollment_comp', 'lesson_progress', ['enrollment_id', 'is_completed'], unique=False)
    op.create_index(op.f('ix_lesson_progress_enrollment_id'), 'lesson_progress', ['enrollment_id'], unique=False)
    op.create_index(op.f('ix_lesson_progress_is_completed'), 'lesson_progress', ['is_completed'], unique=False)
    op.create_index(op.f('ix_lesson_progress_lesson_id'), 'lesson_progress', ['lesson_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_lesson_progress_lesson_id'), table_name='lesson_progress')
    op.drop_index(op.f('ix_lesson_progress_is_completed'), table_name='lesson_progress')
    op.drop_index(op.f('ix_lesson_progress_enrollment_id'), table_name='lesson_progress')
    op.drop_index('ix_lesson_progress_enrollment_comp', table_name='lesson_progress')
    op.drop_table('lesson_progress')

    op.drop_index('ix_materials_lesson_pub', table_name='lesson_materials')
    op.drop_index(op.f('ix_lesson_materials_publish_status'), table_name='lesson_materials')
    op.drop_index(op.f('ix_lesson_materials_lesson_id'), table_name='lesson_materials')
    op.drop_index(op.f('ix_lesson_materials_approval_status'), table_name='lesson_materials')
    op.drop_table('lesson_materials')

    op.drop_index('ix_enrollments_student_status', table_name='enrollments')
    op.drop_index(op.f('ix_enrollments_student_id'), table_name='enrollments')
    op.drop_index(op.f('ix_enrollments_status'), table_name='enrollments')
    op.drop_index(op.f('ix_enrollments_payment_id'), table_name='enrollments')
    op.drop_index('ix_enrollments_course_status', table_name='enrollments')
    op.drop_index(op.f('ix_enrollments_course_id'), table_name='enrollments')
    op.drop_index(op.f('ix_enrollments_access_source'), table_name='enrollments')
    op.drop_table('enrollments')
