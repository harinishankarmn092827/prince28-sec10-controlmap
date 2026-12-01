"""Add embedding cache.

Revision ID: 58ce1159f2ce
Revises: df3bcb2919e8
Create Date: 2026-12-01
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "58ce1159f2ce"
down_revision: Union[str, Sequence[str], None] = "df3bcb2919e8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Create the embedding cache table."""
    op.create_table(
        "embedding_cache",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("model_name", sa.String(length=150), nullable=False),
        sa.Column("dimensions", sa.Integer(), nullable=False),
        sa.Column(
            "embedding",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "content_hash",
            "model_name",
            "dimensions",
            name="uq_embedding_cache_content_model_dimensions",
        ),
    )
    op.create_index(
        "ix_embedding_cache_content_hash",
        "embedding_cache",
        ["content_hash"],
        unique=False,
    )


def downgrade() -> None:
    """Remove the embedding cache table."""
    op.drop_index(
        "ix_embedding_cache_content_hash",
        table_name="embedding_cache",
    )
    op.drop_table("embedding_cache")
