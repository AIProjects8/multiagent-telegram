from Agents.agent_base import AgentBase
from Modules.MessageProcessor.message_processor import Message
from SqlDB.conversation_history import ConversationHistoryService
from langchain_openai import ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage, AIMessage
from langgraph.graph import MessagesState, START, StateGraph
from langgraph.prebuilt import tools_condition, ToolNode
from langgraph.checkpoint.memory import MemorySaver
from config import Config
from typing import Any, Callable
from .tools import add, subtract, multiply, divide, pow, sqrt
import re

class CalculatorAgent(AgentBase):
    TOOL_MESSAGES = {
        'add': "Adding: {a} + {b} = {result}",
        'subtract': "Subtracting: {a} - {b} = {result}",
        'multiply': "Multiplying: {a} × {b} = {result}",
        'divide': "Dividing: {a} ÷ {b} = {result}",
        'pow': "Power: {a}^{b} = {result}",
        'sqrt': "Square root: √{a} = {result}",
    }
    
    def __init__(self, user_id: str, agent_id: str, agent_configuration: dict, questionnaire_answers: dict = None):
        super().__init__(user_id, agent_id, agent_configuration, questionnaire_answers)
        self.conversation_service = ConversationHistoryService()
        self.config = Config.from_env()
        self.llm = ChatOpenAI(
            api_key=self.config.openai_api_key,
            model=self.config.gpt_model,
            temperature=self.agent_configuration.get('temperature', 0.2)
        )
        
        tools = [add, subtract, multiply, divide, pow, sqrt]
        self.llm_with_tools = self.llm.bind_tools(tools)
        
        memory = MemorySaver()
        self.react_graph = self._build_graph(tools, memory)
    
    def _build_graph(self, tools, memory):
        def assistant(state: MessagesState):
            history = self.conversation_service.get_conversation_history(
                self.user_id,
                self.agent_id,
                limit=5,
                exclude_tool_calls=True
            )
            
            history.reverse()
            
            system_msg = SystemMessage(content="You are a calculator. When asked to perform a calculation, you MUST use the available tools. Available tools: add (for addition), subtract (for subtraction), multiply (for multiplication), divide (for division), pow (for exponentiation), sqrt (for square root). After using tools and getting results, respond with ONLY the final numerical result - no explanations, no text, just the number.")
            messages = [system_msg]
            
            for msg in history:
                if msg['role'] == 'user':
                    messages.append(HumanMessage(content=msg['content']))
                elif msg['role'] == 'assistant':
                    messages.append(AIMessage(content=msg['content']))
            
            messages.extend(state["messages"])
            result = self.llm_with_tools.invoke(messages)
            
            return {"messages": [result]}
        
        builder = StateGraph(MessagesState)
        builder.add_node("assistant", assistant)
        builder.add_node("tools", ToolNode(tools))
        builder.add_edge(START, "assistant")
        builder.add_conditional_edges("assistant", tools_condition)
        builder.add_edge("tools", "assistant")
        
        return builder.compile(checkpointer=memory)
    
    def _format_tool_call_message(self, tool_name: str, args: dict, result: str) -> str:
        template = self.TOOL_MESSAGES.get(tool_name)
        if template:
            return self._(template).format(**args, result=result)
        return f"{tool_name}({args}) = {result}"
    
    def _format_final_result_message(self, result: str) -> str:
        return self._("Result: {result}").format(result=result)
    
    def _save_message(self, role: str, content: str, session_id: str):
        self.conversation_service.save_message(
            self.user_id,
            self.agent_id,
            role,
            content,
            session_id=session_id
        )
    
    def _extract_numeric_result(self, text: str) -> str:
        numbers = re.findall(r'-?\d+\.?\d*', text)
        if not numbers:
            return text
        try:
            num_value = float(numbers[-1])
            if num_value.is_integer():
                return str(int(num_value))
            return f"{num_value:.10f}".rstrip('0').rstrip('.')
        except ValueError:
            return numbers[-1]
    
    def _handle_chat_model_end(self, event: dict, pending_tool_calls: dict):
        output = event.get("data", {}).get("output")
        if output and hasattr(output, 'tool_calls') and output.tool_calls:
            for tool_call in output.tool_calls:
                tool_call_id = tool_call.get('id', '')
                pending_tool_calls[tool_call_id] = {
                    'name': tool_call.get('name', 'unknown'),
                    'args': tool_call.get('args', {})
                }
    
    async def _handle_tool_end(self, event: dict, pending_tool_calls: dict, send_message: Callable[[str], Any]):
        tool_output = event.get("data", {}).get("output")
        if tool_output is not None:
            tool_call_id = tool_output.tool_call_id if hasattr(tool_output, 'tool_call_id') else None
            result_value = tool_output.content if hasattr(tool_output, 'content') else str(tool_output)
            
            if tool_call_id and tool_call_id in pending_tool_calls:
                tool_info = pending_tool_calls.pop(tool_call_id)
                tool_msg = self._format_tool_call_message(tool_info['name'], tool_info['args'], result_value)
                await send_message(tool_msg)
    
    def _save_conversation(self, user_input: str, response: str, result_messages: list, session_id: str):
        self._save_message('user', user_input, session_id)
        self._save_message('assistant', response, session_id)
        for msg in result_messages:
            if hasattr(msg, 'tool_calls') and msg.tool_calls:
                for tool_call in msg.tool_calls:
                    self._save_message('tool', f"{tool_call['name']}({tool_call.get('args', {})})", session_id)
    
    async def ask(self, message: Message, send_message: Callable[[str], Any], stream_chunk: Callable[[str, str], Any] = None) -> str:
        session_id = f"{self.user_id}:{self.agent_id}"
        
        try:
            config = {"configurable": {"thread_id": session_id}}
            messages = [HumanMessage(content=message.text)]
            
            pending_tool_calls = {}
            
            async for event in self.react_graph.astream_events({"messages": messages}, config, version="v2"):
                event_type = event.get("event")
                
                if event_type == "on_chat_model_end":
                    self._handle_chat_model_end(event, pending_tool_calls)
                elif event_type == "on_tool_end":
                    await self._handle_tool_end(event, pending_tool_calls, send_message)
            
            final_state = self.react_graph.get_state(config)
            result_messages = final_state.values.get("messages", [])
            
            last_message = result_messages[-1] if result_messages else None
            response_content = last_message.content if last_message and hasattr(last_message, 'content') else ""
            
            response_content = self._extract_numeric_result(response_content)
            
            self._save_conversation(message.text, response_content, result_messages, session_id)
            
            final_result_msg = self._format_final_result_message(response_content)
            return self.response(final_result_msg)
        except Exception as e:
            import traceback
            traceback.print_exc()
            error_msg = self._("Error processing calculation: {error}").format(error=str(e))
            self._save_message('user', message.text, session_id)
            self._save_message('assistant', error_msg, session_id)
            return self.response(error_msg)
    
    @property
    def name(self) -> str:
        return "calculator"

