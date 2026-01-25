from sqlalchemy.orm import Session
from .database import engine
from .models import SessionSummary
from typing import Optional


class SessionSummaryService:
    def __init__(self):
        self.engine = engine

    def _get_session(self) -> Session:
        return Session(self.engine)

    def get_summary(self, session_id: str) -> Optional[SessionSummary]:
        session = self._get_session()
        try:
            return session.query(SessionSummary).filter(SessionSummary.id == session_id).first()
        finally:
            session.close()

    def create_summary(self, session_id: str, title: str, short_description: str) -> SessionSummary:
        session = self._get_session()
        try:
            summary = SessionSummary(
                id=session_id,
                title=title,
                short_description=short_description
            )
            session.add(summary)
            session.commit()
            session.refresh(summary)
            return summary
        finally:
            session.close()

    def get_summaries(self, session_ids: list[str]) -> dict[str, SessionSummary]:
        if not session_ids:
            return {}
        session = self._get_session()
        try:
            summaries = session.query(SessionSummary).filter(SessionSummary.id.in_(session_ids)).all()
            return {summary.id: summary for summary in summaries}
        finally:
            session.close()
