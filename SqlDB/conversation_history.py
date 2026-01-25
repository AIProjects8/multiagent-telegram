from sqlalchemy.orm import Session
from sqlalchemy import desc, func
from .database import engine
from .models import ConversationHistory
from typing import List, Optional
import uuid

class ConversationHistoryService:
    def __init__(self):
        self.engine = engine
    
    def _get_session(self) -> Session:
        return Session(self.engine)
    
    def save_message(self, user_id: str, agent_id: str, role: str, content: str, session_id: str = None) -> str:
        session = self._get_session()
        try:
            if session_id is None:
                session_id = f"{user_id}:{agent_id}"
            
            conversation_message = ConversationHistory(
                user_id=uuid.UUID(user_id),
                agent_id=uuid.UUID(agent_id),
                role=role,
                content=content,
                session_id=session_id
            )
            
            session.add(conversation_message)
            session.commit()
            
            return str(conversation_message.id)
        finally:
            session.close()
    
    def get_conversation_history(self, user_id: str, agent_id: str, limit: Optional[int] = 10, exclude_tool_calls: bool = True, session_id: str = None) -> List[dict]:
        session = self._get_session()
        try:
            query = session.query(ConversationHistory).filter(
                ConversationHistory.user_id == uuid.UUID(user_id),
                ConversationHistory.agent_id == uuid.UUID(agent_id)
            )
            
            if session_id is not None:
                query = query.filter(ConversationHistory.session_id == session_id)
            
            if exclude_tool_calls:
                query = query.filter(ConversationHistory.role != 'tool')
            
            query = query.order_by(desc(ConversationHistory.timestamp))
            
            if limit is not None:
                messages = query.limit(limit).all()
            else:
                messages = query.all()
            
            return [
                {
                    'role': msg.role,
                    'content': msg.content,
                    'timestamp': msg.timestamp,
                    'session_id': msg.session_id
                }
                for msg in messages
            ]
        finally:
            session.close()
    
    def get_last_session_id(self, user_id: str, agent_id: str) -> str | None:
        session = self._get_session()
        try:
            last_message = session.query(ConversationHistory).filter(
                ConversationHistory.user_id == uuid.UUID(user_id),
                ConversationHistory.agent_id == uuid.UUID(agent_id)
            ).order_by(desc(ConversationHistory.timestamp)).first()
            
            return last_message.session_id if last_message else None
        finally:
            session.close()

    def get_recent_session_ids(self, user_id: str, agent_id: str, limit: Optional[int] = 5, role: Optional[str] = None) -> List[str]:
        session = self._get_session()
        try:
            last_timestamp = func.max(ConversationHistory.timestamp).label("last_timestamp")
            query = session.query(
                ConversationHistory.session_id,
                last_timestamp
            ).filter(
                ConversationHistory.user_id == uuid.UUID(user_id),
                ConversationHistory.agent_id == uuid.UUID(agent_id)
            )
            if role is not None:
                query = query.filter(ConversationHistory.role == role)
            query = query.group_by(ConversationHistory.session_id).order_by(desc(last_timestamp))
            if limit is not None:
                query = query.limit(limit)
            rows = query.all()
            return [row.session_id for row in rows if row.session_id]
        finally:
            session.close()

    def get_distinct_session_ids_by_agent(self, agent_id: str, role: Optional[str] = None) -> List[str]:
        session = self._get_session()
        try:
            query = session.query(ConversationHistory.session_id).filter(
                ConversationHistory.agent_id == uuid.UUID(agent_id)
            )
            if role is not None:
                query = query.filter(ConversationHistory.role == role)
            rows = query.distinct().all()
            return [row.session_id for row in rows if row.session_id]
        finally:
            session.close()

    def get_first_message_content(self, agent_id: str, session_id: str, role: Optional[str] = None, user_id: Optional[str] = None) -> Optional[str]:
        session = self._get_session()
        try:
            query = session.query(ConversationHistory).filter(
                ConversationHistory.agent_id == uuid.UUID(agent_id),
                ConversationHistory.session_id == session_id
            )
            if user_id is not None:
                query = query.filter(ConversationHistory.user_id == uuid.UUID(user_id))
            if role is not None:
                query = query.filter(ConversationHistory.role == role)
            message = query.order_by(ConversationHistory.timestamp.asc()).first()
            return message.content if message else None
        finally:
            session.close()