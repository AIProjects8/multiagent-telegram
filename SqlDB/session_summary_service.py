from sqlalchemy.orm import Session
from sqlalchemy import desc
from .database import engine
from .models import SessionSummary, ConversationHistory
from typing import List, Optional
import uuid


class SessionSummaryService:
    def __init__(self):
        self.engine = engine
    
    def _get_session(self) -> Session:
        return Session(self.engine)
    
    def create_session_summary(self, session_id: str, user_id: str, agent_id: str, title: str = None, short_description: str = None) -> str:
        session = self._get_session()
        try:
            existing = session.query(SessionSummary).filter(
                SessionSummary.id == session_id,
                SessionSummary.user_id == uuid.UUID(user_id),
                SessionSummary.agent_id == uuid.UUID(agent_id)
            ).first()
            
            if existing:
                return str(existing.id)
            
            summary = SessionSummary(
                id=session_id,
                user_id=uuid.UUID(user_id),
                agent_id=uuid.UUID(agent_id),
                title=title,
                short_description=short_description
            )
            
            session.add(summary)
            session.commit()
            
            return str(summary.id)
        finally:
            session.close()
    
    def get_session_summary(self, session_id: str, user_id: str, agent_id: str) -> Optional[dict]:
        session = self._get_session()
        try:
            summary = session.query(SessionSummary).filter(
                SessionSummary.id == session_id,
                SessionSummary.user_id == uuid.UUID(user_id),
                SessionSummary.agent_id == uuid.UUID(agent_id)
            ).first()
            
            if not summary:
                return None
            
            return {
                'id': summary.id,
                'user_id': str(summary.user_id),
                'agent_id': str(summary.agent_id),
                'title': summary.title,
                'short_description': summary.short_description,
                'created_at': summary.created_at
            }
        finally:
            session.close()
    
    def update_session_summary(self, session_id: str, user_id: str, agent_id: str, title: str = None, short_description: str = None) -> bool:
        session = self._get_session()
        try:
            summary = session.query(SessionSummary).filter(
                SessionSummary.id == session_id,
                SessionSummary.user_id == uuid.UUID(user_id),
                SessionSummary.agent_id == uuid.UUID(agent_id)
            ).first()
            
            if not summary:
                return False
            
            if title is not None:
                summary.title = title
            if short_description is not None:
                summary.short_description = short_description
            
            session.commit()
            return True
        finally:
            session.close()
    
    def session_summary_exists(self, session_id: str, user_id: str, agent_id: str) -> bool:
        session = self._get_session()
        try:
            existing = session.query(SessionSummary).filter(
                SessionSummary.id == session_id,
                SessionSummary.user_id == uuid.UUID(user_id),
                SessionSummary.agent_id == uuid.UUID(agent_id)
            ).first()
            return existing is not None
        finally:
            session.close()
    
    def get_user_sessions(self, user_id: str, agent_id: str, limit: int = 5) -> List[dict]:
        session = self._get_session()
        try:
            unique_session_ids = session.query(ConversationHistory.session_id).filter(
                ConversationHistory.user_id == uuid.UUID(user_id),
                ConversationHistory.agent_id == uuid.UUID(agent_id)
            ).distinct().subquery()
            
            summaries = session.query(SessionSummary).filter(
                SessionSummary.user_id == uuid.UUID(user_id),
                SessionSummary.agent_id == uuid.UUID(agent_id),
                SessionSummary.id.in_(unique_session_ids)
            ).order_by(desc(SessionSummary.created_at)).limit(limit).all()
            
            return [
                {
                    'id': s.id,
                    'title': s.title,
                    'short_description': s.short_description,
                    'created_at': s.created_at
                }
                for s in summaries
            ]
        finally:
            session.close()
    
    def get_all_youtube_sessions_for_migration(self, agent_id: str) -> List[dict]:
        session = self._get_session()
        try:
            unique_sessions = session.query(
                ConversationHistory.session_id,
                ConversationHistory.user_id
            ).filter(
                ConversationHistory.agent_id == uuid.UUID(agent_id)
            ).distinct().all()
            
            return [
                {
                    'session_id': s.session_id,
                    'user_id': str(s.user_id)
                }
                for s in unique_sessions
                if s.session_id and not s.session_id.startswith(str(s.user_id))
            ]
        finally:
            session.close()
