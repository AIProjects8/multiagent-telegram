"""add hello world agent

Revision ID: 001
Revises: 000
Create Date: 2024-12-09 12:00:00.000000

"""
from typing import Sequence, Union
import json

from alembic import op
from sqlalchemy import text

revision: str = '001'
down_revision: Union[str, None] = '000'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()
    
    keyword_updates = [
        {"name": "configuration", "keywords": "configuration,konfiguracja,konfig,config"},
        {"name": "weather", "keywords": "weather,pogoda,pogodowy,pogodny,pogodę,pogode"},
        {"name": "time", "keywords": "time,clock,czas,zegarek"},
        {"name": "calculator", "keywords": "calculator,calc,kalkulator"},
    ]
    
    for update in keyword_updates:
        conn.execute(
            text("UPDATE agents SET keywords = :keywords WHERE name = :name"),
            update
        )
    
    existing_agent = conn.execute(
        text("SELECT id FROM agents WHERE name = :name"),
        {"name": "helloworld"}
    ).fetchone()
    
    if not existing_agent:
        conn.execute(
            text("""
                INSERT INTO agents (name, keywords, configuration, display_name)
                VALUES (:name, :keywords, CAST(:configuration AS jsonb), CAST(:display_name AS jsonb))
            """),
            {
                "name": "helloworld",
                "keywords": "hello world,helloworld",
                "configuration": json.dumps({"temperature": 0.7}),
                "display_name": json.dumps({"en": "Hello World", "pl": "Hello World"})
            }
        )


def downgrade() -> None:
    conn = op.get_bind()
    conn.execute(
        text("DELETE FROM agents WHERE name = :name"),
        {"name": "helloworld"}
    )
