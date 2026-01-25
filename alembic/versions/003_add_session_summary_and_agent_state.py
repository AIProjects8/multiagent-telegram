from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy import text

revision: str = '003'
down_revision: Union[str, None] = '002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('agent_items', sa.Column('current_state', postgresql.JSON(astext_type=sa.Text()), nullable=True))
    op.create_table(
        'session_summary',
        sa.Column('id', sa.String(255), primary_key=True),
        sa.Column('title', sa.Text(), nullable=False),
        sa.Column('short_description', sa.Text(), nullable=False)
    )

    conn = op.get_bind()
    conn.execute(text(r"""
        UPDATE conversation_history
        SET session_id = regexp_replace(session_id, '^https?://(?:www\.)?youtube\.com/watch\?v=([\w-]+).*$', '\1')
        WHERE session_id ~ '^https?://(?:www\.)?youtube\.com/watch\?v='
    """))
    conn.execute(text(r"""
        UPDATE conversation_history
        SET session_id = regexp_replace(session_id, '^https?://(?:www\.)?youtu\.be/([\w-]+).*$', '\1')
        WHERE session_id ~ '^https?://(?:www\.)?youtu\.be/'
    """))
    conn.execute(text(r"""
        UPDATE conversation_history
        SET session_id = regexp_replace(session_id, '^https?://(?:www\.)?youtube\.com/embed/([\w-]+).*$', '\1')
        WHERE session_id ~ '^https?://(?:www\.)?youtube\.com/embed/'
    """))


def downgrade() -> None:
    op.drop_table('session_summary')
    op.drop_column('agent_items', 'current_state')
