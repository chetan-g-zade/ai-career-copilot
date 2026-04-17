"""create resumes table

Revision ID: 002
Revises: 001
Create Date: 2024-01-02 00:00:00.000000

"""
from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        "CREATE TYPE resume_file_type AS ENUM ('pdf', 'docx', 'txt')"
    )
    op.execute(
        "CREATE TYPE parse_status AS ENUM ('pending', 'parsing', 'completed', 'failed')"
    )

    op.create_table(
        "resumes",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column(
            "user_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("original_filename", sa.String(512), nullable=False),
        sa.Column("stored_filename", sa.String(512), nullable=False),
        sa.Column(
            "file_type",
            sa.Enum("pdf", "docx", "txt", name="resume_file_type", create_type=False),
            nullable=False,
        ),
        sa.Column("file_size_bytes", sa.Integer(), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=True),
        sa.Column(
            "parse_status",
            sa.Enum("pending", "parsing", "completed", "failed",
                    name="parse_status", create_type=False),
            nullable=False,
            server_default="pending",
        ),
        sa.Column("parse_error", sa.Text(), nullable=True),
        sa.Column("parsed_data", JSONB(), nullable=True),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column("version", sa.Integer(), nullable=False, server_default="1"),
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
    )
    op.create_index("ix_resumes_user_id", "resumes", ["user_id"])
    op.create_index("ix_resumes_created_at", "resumes", ["created_at"])
    op.create_index("ix_resumes_parse_status", "resumes", ["parse_status"])


def downgrade() -> None:
    op.drop_index("ix_resumes_parse_status", table_name="resumes")
    op.drop_index("ix_resumes_created_at", table_name="resumes")
    op.drop_index("ix_resumes_user_id", table_name="resumes")
    op.drop_table("resumes")
    op.execute("DROP TYPE parse_status")
    op.execute("DROP TYPE resume_file_type")
