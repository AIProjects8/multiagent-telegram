from sqlalchemy.orm import Session
from .database import engine
from .models import AgentItem
from typing import Optional
import uuid


class AgentItemService:
    def __init__(self):
        self.engine = engine

    def _get_session(self) -> Session:
        return Session(self.engine)

    def get_current_state(self, user_id: str, agent_id: str) -> Optional[dict]:
        session = self._get_session()
        try:
            agent_item = session.query(AgentItem).filter(
                AgentItem.user_id == uuid.UUID(user_id),
                AgentItem.agent_id == uuid.UUID(agent_id)
            ).first()
            return agent_item.current_state if agent_item else None
        finally:
            session.close()

    def set_current_state(self, user_id: str, agent_id: str, state: Optional[dict]) -> None:
        session = self._get_session()
        try:
            agent_item = session.query(AgentItem).filter(
                AgentItem.user_id == uuid.UUID(user_id),
                AgentItem.agent_id == uuid.UUID(agent_id)
            ).first()
            if not agent_item:
                agent_item = AgentItem(
                    user_id=uuid.UUID(user_id),
                    agent_id=uuid.UUID(agent_id),
                    questionnaire_answers=None,
                    questionnaire_completed=False,
                    current_state=state
                )
                session.add(agent_item)
            else:
                agent_item.current_state = state
            session.commit()
        finally:
            session.close()
