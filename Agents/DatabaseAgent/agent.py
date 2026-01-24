from Agents.agent_base import AgentBase
from typing import Any, Callable
from Modules.MessageProcessor.message_processor import Message


class DatabaseAgent(AgentBase):
    def __init__(self, user_id: str, agent_id: str, agent_configuration: dict, questionnaire_answers: dict = None):
        super().__init__(user_id, agent_id, agent_configuration, questionnaire_answers)

    async def ask(self, message: Message, send_message: Callable[[str], Any], stream_chunk: Callable[[str, str], Any] = None) -> str:
        response_content = self._("Hey, I'm database agent")
        self._save_user_message(message)
        self._save_assistant_message(response_content)
        return self.response(response_content)

    @property
    def name(self) -> str:
        return "database"
