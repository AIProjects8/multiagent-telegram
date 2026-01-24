"""add database agent

Revision ID: 002
Revises: 001
Create Date: 2026-01-24 12:00:00.000000

"""
from typing import Sequence, Union
import json

from alembic import op
from sqlalchemy import text

revision: str = '002'
down_revision: Union[str, None] = '001'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()

    existing_agent = conn.execute(
        text("SELECT id FROM agents WHERE name = :name"),
        {"name": "database"}
    ).fetchone()

    if not existing_agent:
        conn.execute(
            text("""
                INSERT INTO agents (name, keywords, configuration, display_name)
                VALUES (:name, :keywords, CAST(:configuration AS jsonb), CAST(:display_name AS jsonb))
            """),
            {
                "name": "database",
                "keywords": "database,db,baza danych,baza",
                "configuration": json.dumps({"temperature": 0.7}),
                "display_name": json.dumps({"en": "Database", "pl": "Baza Danych"})
            }
        )


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(
        text("DELETE FROM agents WHERE name = :name"),
        {"name": "database"}
    )
