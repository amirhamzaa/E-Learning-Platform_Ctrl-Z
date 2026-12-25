"""create_certificate_and_review_tables

Revision ID: ef368db32051
Revises: 89d2ff5e466d
Create Date: 2026-11-19 12:46:15.696122
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'ef368db32051'
down_revision: Union[str, Sequence[str], None] = '89d2ff5e466d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # 1. course_reviews table
    op.create_table(
        'course_reviews',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('course_id', sa.BigInteger(), nullable=False),
        sa.Column('student_id', sa.BigInteger(), nullable=False),
        sa.Column('rating', sa.Integer(), nullable=False),
        sa.Column('review_text', sa.Text(), nullable=True),
        sa.Column('status', sa.Enum('pending', 'approved', 'rejected', 'hidden', name='reviewstatus'), nullable=False),
        sa.Column('moderated_by_admin_id', sa.BigInteger(), nullable=True),
        sa.Column('moderation_note', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['course_id'], ['courses.id'], name=op.f('fk_course_reviews_course_id_courses'), ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['moderated_by_admin_id'], ['users.id'], name=op.f('fk_course_reviews_moderated_by_admin_id_users'), ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['student_id'], ['users.id'], name=op.f('fk_course_reviews_student_id_users'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_course_reviews')),
        sa.UniqueConstraint('student_id', 'course_id', name='uq_review_student_course')
    )
    op.create_index(op.f('ix_course_reviews_course_id'), 'course_reviews', ['course_id'], unique=False)
    op.create_index(op.f('ix_course_reviews_status'), 'course_reviews', ['status'], unique=False)
    op.create_index(op.f('ix_course_reviews_student_id'), 'course_reviews', ['student_id'], unique=False)
    op.create_index('ix_reviews_course_status', 'course_reviews', ['course_id', 'status'], unique=False)

    # 2. certificates table
    op.create_table(
        'certificates',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('certificate_number', sa.String(length=50), nullable=False),
        sa.Column('student_id', sa.BigInteger(), nullable=False),
        sa.Column('course_id', sa.BigInteger(), nullable=False),
        sa.Column('enrollment_id', sa.BigInteger(), nullable=True),
        sa.Column('title', sa.String(length=255), nullable=False),
        sa.Column('student_name', sa.String(length=150), nullable=False),
        sa.Column('course_title', sa.String(length=255), nullable=False),
        sa.Column('issue_date', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
        sa.Column('pdf_path', sa.String(length=500), nullable=True),
        sa.Column('verification_url', sa.String(length=500), nullable=True),
        sa.Column('is_revoked', sa.Boolean(), nullable=False),
        sa.Column('revoked_reason', sa.Text(), nullable=True),
        sa.Column('revoked_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['course_id'], ['courses.id'], name=op.f('fk_certificates_course_id_courses'), ondelete='RESTRICT'),
        sa.ForeignKeyConstraint(['enrollment_id'], ['enrollments.id'], name=op.f('fk_certificates_enrollment_id_enrollments'), ondelete='SET NULL'),
        sa.ForeignKeyConstraint(['student_id'], ['users.id'], name=op.f('fk_certificates_student_id_users'), ondelete='RESTRICT'),
        sa.PrimaryKeyConstraint('id', name=op.f('pk_certificates')),
        sa.UniqueConstraint('student_id', 'course_id', name='uq_cert_student_course')
    )
    op.create_index('ix_cert_student_course', 'certificates', ['student_id', 'course_id'], unique=False)
    op.create_index(op.f('ix_certificates_certificate_number'), 'certificates', ['certificate_number'], unique=True)
    op.create_index(op.f('ix_certificates_course_id'), 'certificates', ['course_id'], unique=False)
    op.create_index(op.f('ix_certificates_enrollment_id'), 'certificates', ['enrollment_id'], unique=False)
    op.create_index(op.f('ix_certificates_student_id'), 'certificates', ['student_id'], unique=False)


def downgrade() -> None:
    # 2. drop certificates
    op.drop_index(op.f('ix_certificates_student_id'), table_name='certificates')
    op.drop_index(op.f('ix_certificates_enrollment_id'), table_name='certificates')
    op.drop_index(op.f('ix_certificates_course_id'), table_name='certificates')
    op.drop_index(op.f('ix_certificates_certificate_number'), table_name='certificates')
    op.drop_index('ix_cert_student_course', table_name='certificates')
    op.drop_table('certificates')

    # 1. drop course_reviews
    op.drop_index('ix_reviews_course_status', table_name='course_reviews')
    op.drop_index(op.f('ix_course_reviews_student_id'), table_name='course_reviews')
    op.drop_index(op.f('ix_course_reviews_status'), table_name='course_reviews')
    op.drop_index(op.f('ix_course_reviews_course_id'), table_name='course_reviews')
    op.drop_table('course_reviews')
