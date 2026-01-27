from Agents.agent_base import AgentBase
from Modules.MessageProcessor.message_processor import Message
from SqlDB.conversation_history import ConversationHistoryService
from SqlDB.session_summary import SessionSummaryService
from SqlDB.database import Session, engine
from SqlDB.models import Agent
from langchain_openai import ChatOpenAI
from config import Config
from typing import Any, Callable
from Agents.YoutubeAgent.youtube_tools import extract_video_id, get_video_metadata, fetch_transcription
from Agents.YoutubeAgent.transcription_tools import generate_short_description, generate_title_from_transcription


class MigrationAgent(AgentBase):
    def __init__(self, user_id: str, agent_id: str, agent_configuration: dict, questionnaire_answers: dict = None):
        super().__init__(user_id, agent_id, agent_configuration, questionnaire_answers)
        self.conversation_service = ConversationHistoryService()
        self.session_summary_service = SessionSummaryService()
        self.config = Config.from_env()
        self.llm = ChatOpenAI(
            api_key=self.config.openai_api_key,
            model=self.config.gpt_model,
            temperature=self.agent_configuration.get('temperature', 0.2)
        )

    def _get_default_session_id(self) -> str:
        return f"{self.user_id}:{self.agent_id}"

    def _get_youtube_agent_id(self) -> str | None:
        session = Session(engine)
        try:
            agent = session.query(Agent).filter(Agent.name == "youtube").first()
            return str(agent.id) if agent else None
        finally:
            session.close()

    def _normalize_session_id(self, session_id: str) -> str:
        if session_id.startswith("http"):
            try:
                return extract_video_id(session_id)
            except Exception:
                return session_id
        return session_id

    def _save_message(self, role: str, content: str, session_id: str):
        self.conversation_service.save_message(
            self.user_id,
            self.agent_id,
            role,
            content,
            session_id=session_id
        )

    async def ask(self, message: Message, send_message: Callable[[str], Any], stream_chunk: Callable[[str, str], Any] = None) -> str:
        session_id = self._get_default_session_id()
        youtube_agent_id = self._get_youtube_agent_id()
        if not youtube_agent_id:
            response = "YouTube agent not found."
            self._save_message('user', message.text, session_id)
            self._save_message('assistant', response, session_id)
            return self.response(response)
        session_ids = self.conversation_service.get_distinct_session_ids_by_agent(
            youtube_agent_id,
            role="tool"
        )
        created = 0
        skipped = 0
        failed = 0
        for raw_session_id in session_ids:
            normalized_session_id = self._normalize_session_id(raw_session_id)
            if self.session_summary_service.get_summary(normalized_session_id):
                skipped += 1
                continue
            transcription = self.conversation_service.get_first_message_content(
                youtube_agent_id,
                normalized_session_id,
                role="tool"
            )
            if not transcription and normalized_session_id != raw_session_id:
                transcription = self.conversation_service.get_first_message_content(
                    youtube_agent_id,
                    raw_session_id,
                    role="tool"
                )
            if not transcription:
                try:
                    video_url = f"https://www.youtube.com/watch?v={normalized_session_id}"
                    transcription = fetch_transcription(video_url, language="en")
                except Exception:
                    failed += 1
                    continue
            video_title, _ = get_video_metadata(normalized_session_id)
            if not video_title or video_title == "Unknown Title":
                video_title = await generate_title_from_transcription(transcription, self.llm)
            short_description = await generate_short_description(transcription, self.llm)
            self.session_summary_service.create_summary(
                normalized_session_id,
                video_title,
                short_description
            )
            created += 1
        response = f"Migration complete. Created: {created}, skipped: {skipped}, failed: {failed}"
        self._save_message('user', message.text, session_id)
        self._save_message('assistant', response, session_id)
        return self.response(response)

    @property
    def name(self) -> str:
        return "migration"
