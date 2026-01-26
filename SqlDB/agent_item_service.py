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
    
    def get_agent_item(self, user_id: str, agent_id: str) -> Optional[AgentItem]:
        session = self._get_session()
        try:
            agent_item = session.query(AgentItem).filter(
                AgentItem.user_id == uuid.UUID(user_id),
                AgentItem.agent_id == uuid.UUID(agent_id)
            ).first()
            return agent_item
        finally:
            session.close()
    
    def get_current_session_id(self, user_id: str, agent_id: str) -> Optional[str]:
        session = self._get_session()
        try:
            agent_item = session.query(AgentItem).filter(
                AgentItem.user_id == uuid.UUID(user_id),
                AgentItem.agent_id == uuid.UUID(agent_id)
            ).first()
            
            if not agent_item or not agent_item.current_state:
                return None
            
            return agent_item.current_state.get('current_session_id', None)
        finally:
            session.close()
    
    def set_current_session_id(self, user_id: str, agent_id: str, session_id: str) -> bool:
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
                    questionnaire_answers={},
                    questionnaire_completed=False,
                    current_state={'current_session_id': session_id}
                )
                session.add(agent_item)
            else:
                current_state = agent_item.current_state or {}
                current_state['current_session_id'] = session_id
                agent_item.current_state = current_state
                from sqlalchemy.orm.attributes import flag_modified
                flag_modified(agent_item, 'current_state')
            
            session.commit()
            return True
        finally:
            session.close()
    
    def clear_current_session_id(self, user_id: str, agent_id: str) -> bool:
        session = self._get_session()
        try:
            agent_item = session.query(AgentItem).filter(
                AgentItem.user_id == uuid.UUID(user_id),
                AgentItem.agent_id == uuid.UUID(agent_id)
            ).first()
            
            if not agent_item:
                return True
            
            current_state = agent_item.current_state or {}
            current_state['current_session_id'] = ''
            agent_item.current_state = current_state
            from sqlalchemy.orm.attributes import flag_modified
            flag_modified(agent_item, 'current_state')
            
            session.commit()
            return True
        finally:
            session.close()
    
    def has_valid_session(self, user_id: str, agent_id: str) -> bool:
        session_id = self.get_current_session_id(user_id, agent_id)
        return session_id is not None and session_id != ''
