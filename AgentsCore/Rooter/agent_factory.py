import importlib
import logging
import os
import sys
import types
from pathlib import Path
from typing import Dict, Type, Optional
from Agents.agent_base import AgentBase

logger = logging.getLogger(__name__)

class AgentFactory:    
    _agents_cache: Dict[str, Type[AgentBase]] = {}
    _agents_path = "Agents"
    _agents_index = None

    @classmethod
    def _get_project_root(cls) -> Path:
        return Path(__file__).resolve().parents[2]
    
    @classmethod
    def _get_external_agents_dir(cls) -> Optional[Path]:
        agents_dir = os.getenv("AGENTS_DIR", "").strip()
        if not agents_dir:
            logger.info("AGENTS_DIR not set, using only default agents directory")
            return None
        external_path = (cls._get_project_root() / agents_dir).resolve()
        if not external_path.exists() or not external_path.is_dir():
            logger.warning(f"AGENTS_DIR not found: {external_path}")
            return None
        logger.info(f"AGENTS_DIR is set, loading external agents from: {external_path}")
        return external_path
    
    @classmethod
    def _get_agents_roots(cls) -> list[Path]:
        internal_path = cls._get_project_root() / cls._agents_path
        roots = [internal_path]
        external_path = cls._get_external_agents_dir()
        if external_path and external_path != internal_path:
            roots.append(external_path)
        return roots
    
    @classmethod
    def _build_agents_index(cls) -> Dict[str, dict]:
        agents_index: Dict[str, dict] = {}
        internal_path = cls._get_project_root() / cls._agents_path
        for root in cls._get_agents_roots():
            if not root.exists():
                logger.warning(f"Agents root not found: {root}")
                continue
            for item in os.listdir(root):
                if item.endswith("Agent") and os.path.isdir(os.path.join(root, item)):
                    agent_name = item.replace("Agent", "")
                    agent_key = agent_name.lower()
                    if agent_key in agents_index:
                        raise ValueError(f"Duplicate agent name detected: {agent_key}")
                    agents_index[agent_key] = {
                        "root": root,
                        "folder": item,
                        "internal": root == internal_path
                    }
        return agents_index
    
    @classmethod
    def _get_agents_index(cls) -> Dict[str, dict]:
        if cls._agents_index is None:
            cls._agents_index = cls._build_agents_index()
        return cls._agents_index
    
    @classmethod
    def _ensure_external_package(cls, agents_root: Path, agent_folder: str) -> str:
        # Creates virtual Python packages at runtime so external agents can be imported dynamically
        base_package = "ExternalAgents"
        if base_package not in sys.modules:
            base_module = types.ModuleType(base_package)
            base_module.__path__ = [str(agents_root)]
            sys.modules[base_package] = base_module
        agent_package = f"{base_package}.{agent_folder}"
        if agent_package not in sys.modules:
            agent_module = types.ModuleType(agent_package)
            agent_module.__path__ = [str(agents_root / agent_folder)]
            sys.modules[agent_package] = agent_module
        return agent_package
    
    @classmethod
    def get_agent_class(cls, agent_name: str) -> Type[AgentBase]:
        agent_key = agent_name.lower()
        if agent_key in cls._agents_cache:
            return cls._agents_cache[agent_key]
        
        agents_index = cls._get_agents_index()
        if agent_key not in agents_index:
            raise ValueError(f"Could not load agent {agent_name}: agent not found")
        
        agent_folder = agents_index[agent_key]["folder"]
        agent_class_name = agent_folder
        
        try:
            if agents_index[agent_key]["internal"]:
                module_path = f"{cls._agents_path}.{agent_folder}.agent"
                module = importlib.import_module(module_path)
            else:
                agents_root = agents_index[agent_key]["root"]
                agent_package = cls._ensure_external_package(agents_root, agent_folder)
                module_path = f"{agent_package}.agent"
                module = importlib.import_module(module_path)
            agent_class = getattr(module, agent_class_name)
            
            if not issubclass(agent_class, AgentBase):
                raise ValueError(f"Agent class {agent_class_name} must inherit from BaseAgent")
            
            cls._agents_cache[agent_key] = agent_class
            return agent_class
            
        except (ImportError, AttributeError) as e:
            raise ValueError(f"Could not load agent {agent_name}: {str(e)}")
    
    @classmethod
    def create_agent(cls, agent_name: str, user_id: str, agent_id: str, agent_configuration: dict, questionnaire_answers: Optional[dict] = None) -> AgentBase:
        agent_class = cls.get_agent_class(agent_name)
        return agent_class(user_id, agent_id, agent_configuration, questionnaire_answers)
    
    @classmethod
    def get_available_agents(cls) -> list[str]:
        agents_index = cls._get_agents_index()
        return sorted(list(agents_index.keys()))
    
    @classmethod
    def agent_exists(cls, agent_name: str) -> bool:
        agents_index = cls._get_agents_index()
        return agent_name.lower() in agents_index