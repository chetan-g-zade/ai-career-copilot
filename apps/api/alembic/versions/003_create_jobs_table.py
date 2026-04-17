"""create jobs table

Revision ID: 003
Revises: 002
Create Date: 2024-01-03 00:00:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "CREATE TYPE job_source AS ENUM "
        "('mock', 'linkedin', 'indeed', 'glassdoor', 'remotive', 'greenhouse')"
    )
    op.execute(
        "CREATE TYPE employment_type AS ENUM "
        "('full_time', 'part_time', 'contract', 'freelance', 'internship')"
    )
    op.execute(
        "CREATE TYPE experience_level AS ENUM "
        "('intern', 'junior', 'mid', 'senior', 'lead', 'principal', 'executive')"
    )
    op.execute(
        "CREATE TYPE job_status AS ENUM ('active', 'closed', 'expired')"
    )

    op.create_table(
        "jobs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "source",
            sa.Enum("mock", "linkedin", "indeed", "glassdoor", "remotive", "greenhouse",
                    name="job_source", create_type=False),
            nullable=False,
        ),
        sa.Column("external_id", sa.String(512), nullable=False),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("company", sa.String(255), nullable=False),
        sa.Column("location", sa.String(255), nullable=False),
        sa.Column("is_remote", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("requirements", sa.Text(), nullable=False, server_default=""),
        sa.Column(
            "employment_type",
            sa.Enum("full_time", "part_time", "contract", "freelance", "internship",
                    name="employment_type", create_type=False),
            nullable=False,
            server_default="full_time",
        ),
        sa.Column(
            "experience_level",
            sa.Enum("intern", "junior", "mid", "senior", "lead", "principal", "executive",
                    name="experience_level", create_type=False),
            nullable=False,
            server_default="mid",
        ),
        sa.Column("skills_required", JSONB(), nullable=False, server_default="[]"),
        sa.Column("skills_preferred", JSONB(), nullable=False, server_default="[]"),
        sa.Column("salary", JSONB(), nullable=True),
        sa.Column("apply_url", sa.String(2048), nullable=False, server_default=""),
        sa.Column(
            "status",
            sa.Enum("active", "closed", "expired", name="job_status", create_type=False),
            nullable=False,
            server_default="active",
        ),
        sa.Column("posted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("raw_data", JSONB(), nullable=False, server_default="{}"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("NOW()"),
        ),
        sa.UniqueConstraint("source", "external_id", name="uq_jobs_source_external_id"),
    )

    # Standard indexes
    op.create_index("ix_jobs_source", "jobs", ["source"])
    op.create_index("ix_jobs_status", "jobs", ["status"])
    op.create_index("ix_jobs_experience_level", "jobs", ["experience_level"])
    op.create_index("ix_jobs_employment_type", "jobs", ["employment_type"])
    op.create_index("ix_jobs_is_remote", "jobs", ["is_remote"])
    op.create_index("ix_jobs_posted_at", "jobs", ["posted_at"])

    # GIN index on JSONB array for skill containment queries
    op.create_index(
        "ix_jobs_skills_required_gin",
        "jobs",
        ["skills_required"],
        postgresql_using="gin",
    )


def downgrade() -> None:
    op.drop_index("ix_jobs_skills_required_gin", table_name="jobs")
    op.drop_index("ix_jobs_posted_at", table_name="jobs")
    op.drop_index("ix_jobs_is_remote", table_name="jobs")
    op.drop_index("ix_jobs_employment_type", table_name="jobs")
    op.drop_index("ix_jobs_experience_level", table_name="jobs")
    op.drop_index("ix_jobs_status", table_name="jobs")
    op.drop_index("ix_jobs_source", table_name="jobs")
    op.drop_table("jobs")
    op.execute("DROP TYPE job_status")
    op.execute("DROP TYPE experience_level")
    op.execute("DROP TYPE employment_type")
    op.execute("DROP TYPE job_source")
