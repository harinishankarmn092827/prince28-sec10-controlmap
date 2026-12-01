"""Use a composite key and PostgreSQL REAL array for embedding cache."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "7ab91c4d20ef"  # pragma: allowlist secret
down_revision: Union[str, Sequence[str], None] = "58ce1159f2ce"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Convert the empty cache table to the target schema."""
    op.drop_index(
        "ix_embedding_cache_content_hash",
        table_name="embedding_cache",
    )

    op.drop_constraint(
        "uq_embedding_cache_content_model_dimensions",
        "embedding_cache",
        type_="unique",
    )

    op.drop_constraint(
        "embedding_cache_pkey",
        "embedding_cache",
        type_="primary",
    )

    op.drop_column("embedding_cache", "id")
    op.drop_column("embedding_cache", "embedding")

    op.alter_column(
        "embedding_cache",
        "content_hash",
        existing_type=sa.String(length=64),
        nullable=False,
        existing_nullable=False,
    )

    op.alter_column(
        "embedding_cache",
        "model_name",
        existing_type=sa.String(length=150),
        nullable=False,
        existing_nullable=False,
    )

    op.alter_column(
        "embedding_cache",
        "dimensions",
        existing_type=sa.Integer(),
        nullable=False,
        existing_nullable=False,
    )

    op.add_column(
        "embedding_cache",
        sa.Column(
            "embedding",
            postgresql.ARRAY(sa.REAL()),
            nullable=False,
        ),
    )

    op.create_primary_key(
        "embedding_cache_pkey",
        "embedding_cache",
        ["content_hash", "model_name", "dimensions"],
    )

    op.create_index(
        "ix_embedding_cache_content_hash",
        "embedding_cache",
        ["content_hash"],
        unique=False,
    )


def downgrade() -> None:
    """Restore the original cache schema."""
    op.drop_index(
        "ix_embedding_cache_content_hash",
        table_name="embedding_cache",
    )

    op.drop_constraint(
        "embedding_cache_pkey",
        "embedding_cache",
        type_="primary",
    )

    op.drop_column("embedding_cache", "embedding")

    op.add_column(
        "embedding_cache",
        sa.Column(
            "id",
            sa.Integer(),
            autoincrement=True,
            nullable=True,
        ),
    )

    op.add_column(
        "embedding_cache",
        sa.Column(
            "embedding",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=True,
        ),
    )

    op.create_primary_key(
        "embedding_cache_pkey",
        "embedding_cache",
        ["id"],
    )

    op.create_unique_constraint(
        "uq_embedding_cache_content_model_dimensions",
        "embedding_cache",
        ["content_hash", "model_name", "dimensions"],
    )

    op.create_index(
        "ix_embedding_cache_content_hash",
        "embedding_cache",
        ["content_hash"],
        unique=False,
    )
