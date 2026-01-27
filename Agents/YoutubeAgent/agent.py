from Agents.agent_base import AgentBase
from Agents.streaming_utils import stream_llm_response
from Modules.MessageProcessor.message_processor import Message
from SqlDB.conversation_history import ConversationHistoryService
from SqlDB.agent_item_service import AgentItemService
from SqlDB.session_summary import SessionSummaryService
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from config import Config
from typing import Any, Callable
import re
from .youtube_tools import (
    extract_youtube_url,
    extract_video_id,
    get_video_metadata,
    fetch_transcription
)
from .transcription_tools import (
    summarize_transcription,
    generate_short_description,
    generate_title_from_transcription
)


class YoutubeAgent(AgentBase):
    def __init__(self, user_id: str, agent_id: str, agent_configuration: dict, questionnaire_answers: dict = None):
        super().__init__(user_id, agent_id, agent_configuration, questionnaire_answers)
        self.conversation_service = ConversationHistoryService()
        self.agent_item_service = AgentItemService()
        self.session_summary_service = SessionSummaryService()
        self.config = Config.from_env()
        self.llm = ChatOpenAI(
            api_key=self.config.openai_api_key,
            model=self.config.gpt_model,
            temperature=self.agent_configuration.get('temperature', 0.2)
        )
        self._app_keyword = (self.config.app_keyword or "").strip().lower()
    
    def _strip_agent_prefix(self, text: str) -> str:
        cleaned = text.strip()
        if not self._app_keyword:
            return cleaned
        lowered = cleaned.lower()
        prefix = f"{self._app_keyword} "
        if lowered.startswith(prefix):
            remainder = cleaned[len(prefix):].strip()
            if remainder.lower().startswith("youtube"):
                remainder = remainder[len("youtube"):].strip()
            return remainder
        return cleaned

    def _parse_list_sessions_command(self, text: str) -> int | None:
        text_lower = text.lower().strip()
        if text_lower in ("list sessions", "list sessios", "wypisz sesje"):
            return 5
        match = re.match(r'^list last "?(\d+)"? sessions$', text_lower)
        if match:
            return int(match.group(1))
        match = re.match(r'^list "?(\d+)"? sessions$', text_lower)
        if match:
            return int(match.group(1))
        match = re.match(r'^wypisz ostatnie "?(\d+)"? sesji$', text_lower)
        if match:
            return int(match.group(1))
        match = re.match(r'^wypisz "?(\d+)"? sesji$', text_lower)
        if match:
            return int(match.group(1))
        return None

    def _parse_switch_session_command(self, text: str) -> int | None:
        text_lower = text.lower().strip()
        match = re.match(r"^switch session (\d+)$", text_lower)
        if match:
            return int(match.group(1))
        match = re.match(r"^przełącz sesję (\d+)$", text_lower)
        if match:
            return int(match.group(1))
        match = re.match(r"^przelacz sesje (\d+)$", text_lower)
        if match:
            return int(match.group(1))
        if text_lower.isdigit():
            return int(text_lower)
        return None

    def _is_clear_session_command(self, text: str) -> bool:
        text_lower = text.lower().strip()
        return text_lower in ("clear session", "clean session", "wyczyść sesję", "wyczysc sesje")

    def _get_default_session_id(self) -> str:
        return f"{self.user_id}:{self.agent_id}"

    def _get_current_session_id(self) -> str | None:
        state = self.agent_item_service.get_current_state(self.user_id, self.agent_id)
        if not state or not isinstance(state, dict):
            return None
        current_session_id = state.get("current_session_id")
        if not current_session_id:
            return None
        return current_session_id

    def _set_current_session_id(self, session_id: str) -> None:
        self.agent_item_service.set_current_state(
            self.user_id,
            self.agent_id,
            {"current_session_id": session_id}
        )

    def _clear_current_session_id(self) -> None:
        self.agent_item_service.set_current_state(
            self.user_id,
            self.agent_id,
            {"current_session_id": ""}
        )

    def _list_sessions(self, limit: int) -> str:
        if limit <= 0:
            limit = 5
        session_ids = self.conversation_service.get_recent_session_ids(
            self.user_id,
            self.agent_id,
            limit=limit,
            role="tool"
        )
        if not session_ids:
            return self._("No sessions available.")
        summaries = self.session_summary_service.get_summaries(session_ids)
        lines = []
        for index, session_id in enumerate(session_ids, start=1):
            summary = summaries.get(session_id)
            title = summary.title if summary and summary.title else session_id
            lines.append(f"{index}. {title}")
        lines.append(self._("If you want to switch session print: switch session <number>."))
        return "\n".join(lines)

    def _switch_session(self, session_number: int) -> str:
        if session_number <= 0:
            return self._("Invalid session number.")
        limit = max(session_number, 5)
        session_ids = self.conversation_service.get_recent_session_ids(
            self.user_id,
            self.agent_id,
            limit=limit,
            role="tool"
        )
        if session_number > len(session_ids):
            return self._("Invalid session number.")
        session_id = session_ids[session_number - 1]
        self._set_current_session_id(session_id)
        summary = self.session_summary_service.get_summary(session_id)
        title = summary.title if summary and summary.title else session_id
        return self._("Switched to session: {title}").format(title=title)

    def _request_youtube_url(self, message_text: str) -> str:
        response = self._("Insert youtube link to generate summary.")
        session_id = self._get_default_session_id()
        self._save_message('user', message_text, session_id)
        self._save_message('assistant', response, session_id)
        return response

    async def _answer_question(self, message_text: str, session_id: str, stream_chunk: Callable[[str, str], Any]) -> str:
        history_messages = self.conversation_service.get_conversation_history(
            self.user_id,
            self.agent_id,
            limit=None,
            exclude_tool_calls=False,
            session_id=session_id
        )
        history_messages.reverse()
        system_prompt = self._("You are a helpful assistant. Answer based on the conversation history and current message. Be straight to the point without long explanations. If the user wants more details, they will ask.")
        messages = [SystemMessage(content=system_prompt)]
        for msg in history_messages:
            if msg['role'] == 'user':
                messages.append(HumanMessage(content=msg['content']))
            elif msg['role'] == 'assistant':
                messages.append(AIMessage(content=msg['content']))
            elif msg['role'] == 'tool':
                messages.append(SystemMessage(content=f"Full video transcription:\n{msg['content']}"))
        messages.append(HumanMessage(content=message_text))
        try:
            response_content = await stream_llm_response(self.llm, messages, stream_chunk)
            self._save_message('user', message_text, session_id)
            self._save_message('assistant', response_content, session_id)
            return response_content
        except Exception as e:
            error_msg = self._("Error generating response: {error}").format(error=str(e))
            self._save_message('assistant', error_msg, session_id)
            return error_msg

    async def _ensure_session_summary(self, session_id: str, transcription: str, language: str, video_title: str | None = None) -> None:
        if self.session_summary_service.get_summary(session_id):
            return
        title = video_title
        if not title or title == "Unknown Title":
            title = await generate_title_from_transcription(transcription, self.llm, language=language)
        short_description = await generate_short_description(transcription, self.llm, language=language)
        self.session_summary_service.create_summary(session_id, title, short_description)

    async def _handle_youtube_url(self, message_text: str, youtube_url: str, send_message: Callable[[str], Any], stream_chunk: Callable[[str, str], Any]) -> str:
        session_id = self._get_default_session_id()
        try:
            video_id = extract_video_id(youtube_url)
            session_id = video_id
            self._set_current_session_id(session_id)
            user_language = self._get_user_language()
            user_transcription = self.conversation_service.get_first_message_content(
                self.agent_id,
                session_id,
                role="tool",
                user_id=self.user_id
            )
            user_summary = self.conversation_service.get_first_message_content(
                self.agent_id,
                session_id,
                role="assistant",
                user_id=self.user_id
            )
            if user_transcription and user_summary:
                self._save_message('user', message_text, session_id)
                self._save_message('assistant', user_summary, session_id)
                await self._ensure_session_summary(session_id, user_transcription, user_language)
                return user_summary
            transcription = user_transcription
            if not transcription:
                transcription = self.conversation_service.get_first_message_content(
                    self.agent_id,
                    session_id,
                    role="tool"
                )
            if not transcription:
                await send_message(self._("Youtube link is correct. Downloading transcription."))
                try:
                    transcription = fetch_transcription(youtube_url, language=user_language)
                except Exception:
                    if user_language != 'en':
                        await send_message(self._("Transcription not available in {language}. Trying English...").format(language=user_language))
                        try:
                            transcription = fetch_transcription(youtube_url, language='en')
                        except Exception:
                            await send_message(self._("Transcription not available in English."))
                            raise
                    else:
                        await send_message(self._("Transcription not available in English."))
                        raise
                await send_message(self._("Transcription downloaded. Generating summary."))
            video_title, video_date = get_video_metadata(video_id)
            if not video_title or video_title == "Unknown Title":
                video_title = await generate_title_from_transcription(transcription, self.llm, language=user_language)
            header = f"""{self._("Title")}: {video_title}
{self._("Publication date")}: {video_date}

"""
            if user_summary:
                full_summary = user_summary
            else:
                summary_content = await summarize_transcription(
                    transcription,
                    self.llm,
                    stream_chunk=stream_chunk,
                    language=user_language
                )
                full_summary = header + summary_content
            self._save_message('user', message_text, session_id)
            if not user_transcription:
                self._save_message('tool', transcription, session_id)
            if not user_summary:
                self._save_message('assistant', full_summary, session_id)
            await self._ensure_session_summary(session_id, transcription, user_language, video_title=video_title)
            return full_summary
        except Exception as e:
            error_msg = self._("Error processing YouTube video: {error}").format(error=str(e))
            self._save_message('assistant', error_msg, session_id)
            return error_msg

    def _save_message(self, role: str, content: str, session_id: str):
        self.conversation_service.save_message(
            self.user_id,
            self.agent_id,
            role,
            content,
            session_id=session_id
        )
    
    
    async def ask(self, message: Message, send_message: Callable[[str], Any], stream_chunk: Callable[[str, str], Any] = None) -> str:
        normalized_text = self._strip_agent_prefix(message.text)
        list_limit = self._parse_list_sessions_command(normalized_text)
        if list_limit is not None:
            response = self._list_sessions(list_limit)
            session_id = self._get_default_session_id()
            self._save_message('user', message.text, session_id)
            self._save_message('assistant', response, session_id)
            return self.response(response)
        if self._is_clear_session_command(normalized_text):
            self._clear_current_session_id()
            response = self._("Session cleared. Insert youtube link to generate summary.")
            session_id = self._get_default_session_id()
            self._save_message('user', message.text, session_id)
            self._save_message('assistant', response, session_id)
            return self.response(response)
        switch_number = self._parse_switch_session_command(normalized_text)
        if switch_number is not None:
            response = self._switch_session(switch_number)
            session_id = self._get_default_session_id()
            self._save_message('user', message.text, session_id)
            self._save_message('assistant', response, session_id)
            return self.response(response)
        youtube_url = extract_youtube_url(normalized_text)
        if youtube_url:
            response = await self._handle_youtube_url(message.text, youtube_url, send_message, stream_chunk)
            return self.response(response)
        current_session_id = self._get_current_session_id()
        if not current_session_id:
            response = self._request_youtube_url(message.text)
            return self.response(response)
        transcription = self.conversation_service.get_first_message_content(
            self.agent_id,
            current_session_id,
            role="tool",
            user_id=self.user_id
        )
        if not transcription:
            response = self._request_youtube_url(message.text)
            return self.response(response)
        response = await self._answer_question(message.text, current_session_id, stream_chunk)
        return self.response(response)
    
    @property
    def name(self) -> str:
        return "youtube"
