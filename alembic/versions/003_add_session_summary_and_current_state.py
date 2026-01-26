"""add session_summary table and current_state column

Revision ID: 003
Revises: 002
Create Date: 2026-01-26 12:00:00.000000

"""
from typing import Sequence, Union
import re
import json

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
from sqlalchemy import text

revision: str = '003'
down_revision: Union[str, None] = '002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def extract_video_id_from_url(url: str) -> str:
    if not url:
        return url
    
    patterns = [
        r'(?:youtube\.com/watch\?v=|youtu\.be/|youtube\.com/embed/)([a-zA-Z0-9_-]{11})',
    ]
    
    for pattern in patterns:
        match = re.search(pattern, url)
        if match:
            return match.group(1)
    
    return url


def upgrade() -> None:
    conn = op.get_bind()
    
    op.add_column(
        'agent_items',
        sa.Column('current_state', postgresql.JSON(astext_type=sa.Text()), nullable=True)
    )
    
    op.create_table(
        'session_summary',
        sa.Column('id', sa.String(255), primary_key=True),
        sa.Column('user_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('agent_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('agents.id'), nullable=False),
        sa.Column('title', sa.Text(), nullable=True),
        sa.Column('short_description', sa.Text(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False, server_default=sa.func.now())
    )
    
    youtube_agent = conn.execute(
        text("SELECT id FROM agents WHERE name = :name"),
        {"name": "youtube"}
    ).fetchone()
    
    if youtube_agent:
        youtube_agent_id = youtube_agent[0]
        
        sessions = conn.execute(
            text("""
                SELECT DISTINCT session_id 
                FROM conversation_history 
                WHERE agent_id = :agent_id AND session_id LIKE '%youtube%'
            """),
            {"agent_id": youtube_agent_id}
        ).fetchall()
        
        for (session_id,) in sessions:
            video_id = extract_video_id_from_url(session_id)
            if video_id and video_id != session_id:
                conn.execute(
                    text("""
                        UPDATE conversation_history 
                        SET session_id = :video_id 
                        WHERE session_id = :old_session_id AND agent_id = :agent_id
                    """),
                    {"video_id": video_id, "old_session_id": session_id, "agent_id": youtube_agent_id}
                )
    
    existing_migration_agent = conn.execute(
        text("SELECT id FROM agents WHERE name = :name"),
        {"name": "migration"}
    ).fetchone()
    
    if not existing_migration_agent:
        conn.execute(
            text("""
                INSERT INTO agents (name, keywords, configuration, display_name)
                VALUES (:name, :keywords, CAST(:configuration AS jsonb), CAST(:display_name AS jsonb))
            """),
            {
                "name": "migration",
                "keywords": "migration,migracja",
                "configuration": json.dumps({"temperature": 0.2}),
                "display_name": json.dumps({"en": "Migration", "pl": "Migracja"})
            }
        )


def downgrade() -> None:
    conn = op.get_bind()
    
    conn.execute(
        text("DELETE FROM agents WHERE name = :name"),
        {"name": "migration"}
    )
    
    op.drop_table('session_summary')
    op.drop_column('agent_items', 'current_state')
