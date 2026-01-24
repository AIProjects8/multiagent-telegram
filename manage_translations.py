#!/usr/bin/env python3
"""
Translation management script for multiagent-telegram project.
This script helps manage gettext translations for all agents.
"""

import os
import subprocess
import sys
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parent

def _load_agents_directories() -> list[Path]:
    directories = [PROJECT_ROOT / "Agents"]
    agents_dir = os.getenv("AGENTS_DIR", "").strip()
    if agents_dir:
        external_path = (PROJECT_ROOT / agents_dir).resolve()
        if external_path.exists() and external_path.is_dir():
            directories.append(external_path)
        else:
            print(f"Warning: AGENTS_DIR path does not exist: {external_path}")
    return directories

agents_directories = _load_agents_directories()

def _load_all_agents() -> list[tuple[str, Path]]:
    agents = []
    for directory in agents_directories:
        for item in directory.iterdir():
            if item.is_dir() and item.name.endswith("Agent"):
                agents.append((item.name, item))
    return agents

all_agents = _load_all_agents()

def find_agent_path(agent_name: str) -> Path | None:
    for name, path in all_agents:
        if name == agent_name:
            return path
    return None

def run_command(cmd, cwd=None):
    try:
        result = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True)
        if result.returncode != 0:
            print(f"Error running command: {cmd}")
            print(f"Error: {result.stderr}")
            return False
        return True
    except Exception as e:
        print(f"Exception running command {cmd}: {e}")
        return False

def update_translations_for_path(agent_name: str, agent_path: Path):
    locale_path = agent_path / "locale"
    if not locale_path.exists():
        print(f"Locale directory not found for {agent_name}")
        return False
    
    for lang_dir in locale_path.iterdir():
        if lang_dir.is_dir() and lang_dir.name != "en":
            lc_messages = lang_dir / "LC_MESSAGES"
            if lc_messages.exists():
                po_file = lc_messages / "messages.po"
                mo_file = lc_messages / "messages.mo"
                
                if po_file.exists():
                    print(f"Compiling {po_file} to {mo_file}")
                    po_abs = po_file.absolute()
                    mo_abs = mo_file.absolute()
                    if run_command(f"msgfmt {po_abs} -o {mo_abs}", cwd=lc_messages):
                        print(f"✓ Compiled {lang_dir.name} for {agent_name}")
                    else:
                        print(f"✗ Failed to compile {lang_dir.name} for {agent_name}")
    
    return True

def update_translations(agent_name: str):
    agent_path = find_agent_path(agent_name)
    if not agent_path:
        print(f"Agent {agent_name} not found in any directory")
        return False
    
    return update_translations_for_path(agent_name, agent_path)

def update_rooter_translations():
    """Update translations for Rooter"""
    rooter_path = Path("AgentsCore/Rooter")
    locale_path = rooter_path / "locale"
    
    if not locale_path.exists():
        print("Locale directory not found for Rooter")
        return False
    
    print("\nProcessing Rooter...")
    for lang_dir in locale_path.iterdir():
        if lang_dir.is_dir():
            lc_messages = lang_dir / "LC_MESSAGES"
            if lc_messages.exists():
                po_file = lc_messages / "messages.po"
                mo_file = lc_messages / "messages.mo"
                
                if po_file.exists():
                    print(f"Compiling {po_file} to {mo_file}")
                    po_abs = po_file.absolute()
                    mo_abs = mo_file.absolute()
                    if run_command(f"msgfmt {po_abs} -o {mo_abs}", cwd=lc_messages):
                        print(f"✓ Compiled {lang_dir.name} for Rooter")
                    else:
                        print(f"✗ Failed to compile {lang_dir.name} for Rooter")
                else:
                    print(f"Warning: {po_file} not found for {lang_dir.name}")
    
    return True

def update_all_translations():
    print("Scanning agent directories:")
    for directory in agents_directories:
        print(f"  - {directory}")
    
    agents = all_agents
    
    print(f"\nUpdating translations for {len(agents)} agents...")
    for agent_name, agent_path in agents:
        print(f"\nProcessing {agent_name} ({agent_path})...")
        update_translations_for_path(agent_name, agent_path)
    
    update_rooter_translations()
    
    print("\nTranslation update complete!")

def extract_messages_for_path(agent_name: str, agent_path: Path):
    locale_path = agent_path / "locale"
    if not locale_path.exists():
        print(f"Locale directory not found for {agent_name}")
        return False
    
    python_files = list(agent_path.rglob("*.py"))
    if not python_files:
        print(f"No Python files found in {agent_name}")
        return False
    
    pot_file = locale_path / "messages.pot"
    files_arg = " ".join(str(f) for f in python_files)
    
    cmd = f"xgettext --from-code=UTF-8 --keyword=_ --keyword=gettext --output={pot_file} {files_arg}"
    
    print(f"Extracting messages for {agent_name}...")
    if run_command(cmd, cwd=agent_path):
        print(f"✓ Created {pot_file}")
        
        for lang_dir in locale_path.iterdir():
            if lang_dir.is_dir() and lang_dir.name != "en":
                lc_messages = lang_dir / "LC_MESSAGES"
                if lc_messages.exists():
                    po_file = lc_messages / "messages.po"
                    if po_file.exists():
                        cmd = f"msgmerge --update {po_file} {pot_file}"
                        if run_command(cmd, cwd=lc_messages):
                            print(f"✓ Updated {po_file}")
                        else:
                            print(f"✗ Failed to update {po_file}")
    else:
        print(f"✗ Failed to create POT file for {agent_name}")
        return False
    
    return True

def extract_messages(agent_name: str):
    agent_path = find_agent_path(agent_name)
    if not agent_path:
        print(f"Agent {agent_name} not found in any directory")
        return False
    
    return extract_messages_for_path(agent_name, agent_path)

def extract_all_messages():
    print("Scanning agent directories:")
    for directory in agents_directories:
        print(f"  - {directory}")
    
    agents = all_agents
    
    print(f"\nExtracting messages for {len(agents)} agents...")
    for agent_name, agent_path in agents:
        print(f"\nProcessing {agent_name} ({agent_path})...")
        extract_messages_for_path(agent_name, agent_path)
    
    print("\nMessage extraction complete!")

def list_agents():
    print("Agent directories:")
    for directory in agents_directories:
        print(f"  - {directory}")
    
    agents = all_agents
    
    print(f"\nDiscovered {len(agents)} agents:")
    for agent_name, agent_path in agents:
        print(f"  - {agent_name} ({agent_path})")

def main():
    if len(sys.argv) < 2:
        print("Usage: python manage_translations.py <command> [agent_name]")
        print("\nCommands:")
        print("  update [agent_name]  - Update translations (compile PO to MO)")
        print("  extract [agent_name] - Extract messages from source files")
        print("  update-all           - Update all agents' translations")
        print("  extract-all          - Extract messages from all agents")
        print("  list                 - List all discovered agents")
        print("\nExamples:")
        print("  python manage_translations.py update WeatherAgent")
        print("  python manage_translations.py extract-all")
        print("  python manage_translations.py list")
        return
    
    command = sys.argv[1]
    
    if command == "update":
        if len(sys.argv) < 3:
            print("Please specify agent name for update command")
            return
        agent_name = sys.argv[2]
        update_translations(agent_name)
    
    elif command == "extract":
        if len(sys.argv) < 3:
            print("Please specify agent name for extract command")
            return
        agent_name = sys.argv[2]
        extract_messages(agent_name)
    
    elif command == "update-all":
        update_all_translations()
    
    elif command == "extract-all":
        extract_all_messages()
    
    elif command == "list":
        list_agents()
    
    else:
        print(f"Unknown command: {command}")
        print("Use 'python manage_translations.py' for help")

if __name__ == "__main__":
    main()
