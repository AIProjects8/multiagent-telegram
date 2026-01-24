from Agents.agent_base import AgentBase
from Modules.MessageProcessor.message_processor import Message
from SqlDB.conversation_history import ConversationHistoryService
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage, ToolMessage
from langgraph.graph import MessagesState, START, StateGraph
from langgraph.prebuilt import tools_condition, ToolNode
from langgraph.checkpoint.memory import MemorySaver
from langchain_mcp_adapters.client import MultiServerMCPClient
from config import Config
from typing import Any, Callable
import asyncio
import logging

logger = logging.getLogger(__name__)


class DatabaseAgent(AgentBase):
    def __init__(self, user_id: str, agent_id: str, agent_configuration: dict, questionnaire_answers: dict = None):
        super().__init__(user_id, agent_id, agent_configuration, questionnaire_answers)
        self.conversation_service = ConversationHistoryService()
        self.config = Config.from_env()
        self.llm = ChatOpenAI(
            api_key=self.config.openai_api_key,
            model=self.config.gpt_model,
            temperature=self.agent_configuration.get('temperature', 0.2)
        )
        self._mcp_client = None
        self._tools = None
        self._react_graph = None

    def _get_mcp_config(self) -> dict:
        import sys
        from pathlib import Path
        postgres_mcp_path = Path(sys.executable).parent / "postgres-mcp"
        return {
            "postgres": {
                "transport": "stdio",
                "command": str(postgres_mcp_path),
                "args": ["--access-mode=unrestricted"],
                "env": {
                    "DATABASE_URI": self.config.database_uri
                }
            }
        }

    async def _initialize_mcp(self):
        if self._mcp_client is None:
            logger.info(f"Initializing MCP client with DATABASE_URI: {self.config.database_uri}")
            self._mcp_client = MultiServerMCPClient(self._get_mcp_config())
            self._tools = await self._mcp_client.get_tools()
            logger.info(f"MCP Tools loaded: {[tool.name for tool in self._tools]}")

            self.llm_with_tools = self.llm.bind_tools(self._tools)

            memory = MemorySaver()
            self._react_graph = self._build_graph(self._tools, memory)

    def _build_graph(self, tools, memory):
        async def assistant(state: MessagesState):
            history = self.conversation_service.get_conversation_history(
                self.user_id,
                self.agent_id,
                limit=5,
                exclude_tool_calls=True
            )

            history.reverse()

            system_msg = SystemMessage(content=self._get_system_prompt())
            messages = [system_msg]

            for msg in history:
                if msg['role'] == 'user':
                    messages.append(HumanMessage(content=msg['content']))
                elif msg['role'] == 'assistant':
                    messages.append(AIMessage(content=msg['content']))

            messages.extend(state["messages"])

            result = await self.llm_with_tools.ainvoke(messages)

            logger.debug(f"LLM response type: {type(result)}")
            if hasattr(result, 'tool_calls') and result.tool_calls:
                logger.debug(f"Tool calls: {result.tool_calls}")

            return {"messages": [result]}

        builder = StateGraph(MessagesState)
        builder.add_node("assistant", assistant)
        builder.add_node("tools", ToolNode(tools))
        builder.add_edge(START, "assistant")
        builder.add_conditional_edges("assistant", tools_condition)
        builder.add_edge("tools", "assistant")

        return builder.compile(checkpointer=memory)

    def _get_system_prompt(self) -> str:
        return """You are a PostgreSQL database assistant with access to MCP (Model Context Protocol) tools for database operations.

You can help users with:
- Exploring database schema (list_schemas, list_objects, get_object_details)
- Executing SQL queries (execute_sql)
- Analyzing query performance (explain_query, get_top_queries)
- Getting index recommendations (analyze_workload_indexes, analyze_query_indexes)
- Checking database health (analyze_db_health)

When users ask about database operations, use the appropriate MCP tools.
Be helpful but cautious with write operations - confirm with users before making changes.
Always explain what you're doing and present results in a clear, readable format.
Respond in the same language as the user's message."""

    def _save_message(self, role: str, content: str, session_id: str):
        self.conversation_service.save_message(
            self.user_id,
            self.agent_id,
            role,
            content,
            session_id=session_id
        )

    async def ask(self, message: Message, send_message: Callable[[str], Any], stream_chunk: Callable[[str, str], Any] = None) -> str:
        session_id = f"{self.user_id}:{self.agent_id}"

        try:
            await self._initialize_mcp()

            config = {"configurable": {"thread_id": session_id}}
            messages = [HumanMessage(content=message.text)]

            logger.info(f"Processing database query: {message.text}")
            result = await self._react_graph.ainvoke({"messages": messages}, config)

            last_message = result['messages'][-1]
            response_content = last_message.content if hasattr(last_message, 'content') else str(last_message)

            self._save_message('user', message.text, session_id)
            self._save_message('assistant', response_content, session_id)

            for msg in result['messages']:
                if hasattr(msg, 'tool_calls') and msg.tool_calls:
                    for tool_call in msg.tool_calls:
                        self._save_message('tool', f"{tool_call['name']}({tool_call.get('args', {})})", session_id)

            return self.response(response_content)

        except Exception as e:
            logger.error(f"Error in DatabaseAgent.ask: {e}", exc_info=True)
            error_msg = self._("Error processing database request: {error}").format(error=str(e))
            self._save_message('user', message.text, session_id)
            self._save_message('assistant', error_msg, session_id)
            return self.response(error_msg)

    @property
    def name(self) -> str:
        return "database"
