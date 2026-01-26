from Agents.agent_base import AgentBase
from Modules.MessageProcessor.message_processor import Message
from SqlDB.conversation_history import ConversationHistoryService
from SqlDB.session_summary_service import SessionSummaryService
from SqlDB.database import Session, engine
from SqlDB.models import Agent
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage
from config import Config
from typing import Any, Callable
import re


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
    
    def _get_youtube_agent_id(self) -> str | None:
        session = Session(engine)
        try:
            agent = session.query(Agent).filter(Agent.name == 'youtube').first()
            return str(agent.id) if agent else None
        finally:
            session.close()
    
    def _extract_title_from_transcription_message(self, content: str) -> str | None:
        title_patterns = [
            r'^Title:\s*(.+)$',
            r'^Tytuł:\s*(.+)$'
        ]
        
        for line in content.split('\n'):
            for pattern in title_patterns:
                match = re.match(pattern, line.strip())
                if match:
                    title = match.group(1).strip()
                    if title and title != "Unknown Title":
                        return title
        return None
    
    async def _generate_title_from_transcription(self, transcription: str) -> str:
        prompt = f"Generate a short title (max 10 words) for the following transcription. Return only the title, nothing else.\n\nTranscription:\n{transcription[:3000]}"
        
        try:
            messages = [HumanMessage(content=prompt)]
            response = await self.llm.ainvoke(messages)
            return response.content.strip()
        except Exception:
            return "Untitled Session"
    
    async def _generate_short_description(self, transcription: str) -> str:
        prompt = f"Generate a one-sentence summary of the following transcription. Keep it very brief and to the point.\n\nTranscription:\n{transcription[:5000]}"
        
        try:
            messages = [HumanMessage(content=prompt)]
            response = await self.llm.ainvoke(messages)
            return response.content.strip()
        except Exception:
            return ""
    
    async def _migrate_sessions(self, send_message: Callable[[str], Any]) -> str:
        youtube_agent_id = self._get_youtube_agent_id()
        if not youtube_agent_id:
            return self._("YouTube agent not found in database.")
        
        sessions = self.session_summary_service.get_all_youtube_sessions_for_migration(youtube_agent_id)
        
        if not sessions:
            return self._("No YouTube sessions found to migrate.")
        
        await send_message(self._("Found {count} sessions to process.").format(count=len(sessions)))
        
        migrated = 0
        skipped = 0
        errors = 0
        
        for session_data in sessions:
            session_id = session_data['session_id']
            user_id = session_data['user_id']
            
            existing = self.session_summary_service.get_session_summary(
                session_id, user_id, youtube_agent_id
            )
            
            if existing:
                skipped += 1
                continue
            
            try:
                history = self.conversation_service.get_conversation_history(
                    user_id,
                    youtube_agent_id,
                    limit=None,
                    exclude_tool_calls=False,
                    session_id=session_id
                )
                
                if not history:
                    skipped += 1
                    continue
                
                history.reverse()
                
                transcription = None
                title = None
                
                for msg in history:
                    if msg['role'] == 'tool':
                        transcription = msg['content']
                        break
                
                for msg in history:
                    if msg['role'] == 'assistant':
                        title = self._extract_title_from_transcription_message(msg['content'])
                        if title:
                            break
                
                if not transcription:
                    skipped += 1
                    continue
                
                if not title:
                    title = await self._generate_title_from_transcription(transcription)
                
                short_description = await self._generate_short_description(transcription)
                
                self.session_summary_service.create_session_summary(
                    session_id=session_id,
                    user_id=user_id,
                    agent_id=youtube_agent_id,
                    title=title,
                    short_description=short_description
                )
                
                migrated += 1
                
                if migrated % 5 == 0:
                    await send_message(self._("Processed {count} sessions...").format(count=migrated))
                    
            except Exception as e:
                errors += 1
                print(f"Error migrating session {session_id}: {e}")
        
        return self._("Migration complete. Migrated: {migrated}, Skipped: {skipped}, Errors: {errors}").format(
            migrated=migrated, skipped=skipped, errors=errors
        )
    
    async def ask(self, message: Message, send_message: Callable[[str], Any], stream_chunk: Callable[[str, str], Any] = None) -> str:
        msg_lower = message.text.lower().strip()
        
        if 'migrate' in msg_lower or 'migruj' in msg_lower:
            result = await self._migrate_sessions(send_message)
            return self.response(result)
        
        return self.response(self._("This agent is used for migrating YouTube session data. Type 'migrate' to start the migration process."))
    
    @property
    def name(self) -> str:
        return "migration"
