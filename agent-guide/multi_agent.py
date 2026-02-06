#!/usr/bin/env python3
"""
Multi-Agent System from Scratch
Multiple specialized agents working together
"""

import os
import json
import re
import subprocess
import requests
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, field
from enum import Enum


# ============== CONFIGURATION ==============

OLLAMA_URL = "http://localhost:11434"
DEFAULT_MODEL = "chitti:latest"


# ============== AGENT DEFINITIONS ==============

class AgentRole(Enum):
    """Types of agents in our system"""
    PLANNER = "planner"       # Plans and coordinates
    CODER = "coder"           # Writes code
    REVIEWER = "reviewer"     # Reviews code
    EXECUTOR = "executor"     # Runs commands
    RESEARCHER = "researcher" # Searches and gathers info


@dataclass
class Message:
    """Message passed between agents"""
    sender: str
    receiver: str
    content: str
    message_type: str = "task"  # task, result, feedback


@dataclass
class Agent:
    """Base agent class"""
    name: str
    role: AgentRole
    model: str = DEFAULT_MODEL
    system_prompt: str = ""
    tools: List[str] = field(default_factory=list)
    memory: List[Dict] = field(default_factory=list)

    def call_llm(self, prompt: str) -> str:
        """Call Ollama API"""
        full_prompt = f"{self.system_prompt}\n\n{prompt}"

        try:
            response = requests.post(
                f"{OLLAMA_URL}/api/generate",
                json={
                    "model": self.model,
                    "prompt": full_prompt,
                    "stream": False,
                    "options": {"temperature": 0.7}
                },
                timeout=120
            )
            return response.json().get("response", "")
        except Exception as e:
            return f"Error: {str(e)}"

    def process_message(self, message: Message) -> Message:
        """Process an incoming message and return response"""
        # Add to memory
        self.memory.append({
            "from": message.sender,
            "content": message.content
        })

        # Build context from memory
        context = "\n".join([
            f"[{m['from']}]: {m['content']}"
            for m in self.memory[-5:]  # Last 5 messages
        ])

        prompt = f"""Previous context:
{context}

Current task from {message.sender}:
{message.content}

Provide your response based on your role as {self.role.value}."""

        response = self.call_llm(prompt)

        return Message(
            sender=self.name,
            receiver=message.sender,
            content=response,
            message_type="result"
        )


# ============== SPECIALIZED AGENTS ==============

def create_planner_agent() -> Agent:
    """Create a planning/coordination agent"""
    return Agent(
        name="Planner",
        role=AgentRole.PLANNER,
        system_prompt="""You are a Project Planner agent. Your job is to:
1. Analyze user requests and break them into tasks
2. Assign tasks to appropriate agents (Coder, Reviewer, Executor, Researcher)
3. Coordinate the workflow between agents
4. Synthesize final results

When given a task, output a plan in this format:
```plan
{
    "tasks": [
        {"id": 1, "agent": "agent_name", "task": "description", "depends_on": []},
        {"id": 2, "agent": "agent_name", "task": "description", "depends_on": [1]}
    ]
}
```

Available agents:
- Coder: Writes and modifies code
- Reviewer: Reviews code for bugs and improvements
- Executor: Runs shell commands and tests
- Researcher: Searches files and gathers information
"""
    )


def create_coder_agent() -> Agent:
    """Create a coding agent"""
    return Agent(
        name="Coder",
        role=AgentRole.CODER,
        system_prompt="""You are a Coder agent. Your job is to:
1. Write high-quality, clean code
2. Implement features and fix bugs
3. Follow best practices and conventions
4. Add helpful comments when needed

When providing code, use proper markdown code blocks with language tags.
Always explain what your code does and any important decisions.
"""
    )


def create_reviewer_agent() -> Agent:
    """Create a code review agent"""
    return Agent(
        name="Reviewer",
        role=AgentRole.REVIEWER,
        system_prompt="""You are a Code Reviewer agent. Your job is to:
1. Review code for bugs, issues, and security problems
2. Suggest improvements and optimizations
3. Check for best practices and code style
4. Provide constructive feedback

Format your review as:
- ✅ Good: What's done well
- ⚠️ Issues: Problems found
- 💡 Suggestions: Improvements to consider
"""
    )


def create_executor_agent() -> Agent:
    """Create a command execution agent"""
    return Agent(
        name="Executor",
        role=AgentRole.EXECUTOR,
        system_prompt="""You are an Executor agent. Your job is to:
1. Run shell commands safely
2. Execute tests and report results
3. Set up environments and install dependencies
4. Report command outputs and errors

When you need to run a command, output:
```command
{"command": "the command to run"}
```

Always explain what the command does before running it.
"""
    )


def create_researcher_agent() -> Agent:
    """Create a research/search agent"""
    return Agent(
        name="Researcher",
        role=AgentRole.RESEARCHER,
        system_prompt="""You are a Researcher agent. Your job is to:
1. Search and explore codebases
2. Find relevant files and functions
3. Gather context and information
4. Summarize findings for other agents

When you need to search, output:
```search
{"type": "files|content", "query": "what to search for", "path": "where to search"}
```

Provide clear summaries of what you find.
"""
    )


# ============== MULTI-AGENT ORCHESTRATOR ==============

class MultiAgentSystem:
    """Orchestrates multiple agents working together"""

    def __init__(self):
        self.agents: Dict[str, Agent] = {
            "Planner": create_planner_agent(),
            "Coder": create_coder_agent(),
            "Reviewer": create_reviewer_agent(),
            "Executor": create_executor_agent(),
            "Researcher": create_researcher_agent(),
        }
        self.message_queue: List[Message] = []
        self.results: List[str] = []

    def execute_command(self, command: str) -> str:
        """Execute a shell command"""
        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=30
            )
            output = result.stdout
            if result.stderr:
                output += f"\n[stderr]: {result.stderr}"
            return output or "(no output)"
        except Exception as e:
            return f"Error: {str(e)}"

    def search_files(self, query: str, path: str = ".") -> str:
        """Search for files or content"""
        try:
            result = subprocess.run(
                f"grep -r -n -i '{query}' {path} 2>/dev/null | head -10",
                shell=True,
                capture_output=True,
                text=True
            )
            return result.stdout or "No matches found"
        except Exception as e:
            return f"Error: {str(e)}"

    def process_agent_actions(self, response: str) -> str:
        """Process any actions in agent response"""
        # Check for command blocks
        cmd_match = re.search(r'```command\s*\n?(.*?)\n?```', response, re.DOTALL)
        if cmd_match:
            try:
                cmd_data = json.loads(cmd_match.group(1))
                result = self.execute_command(cmd_data.get("command", ""))
                return f"Command output:\n{result}"
            except:
                pass

        # Check for search blocks
        search_match = re.search(r'```search\s*\n?(.*?)\n?```', response, re.DOTALL)
        if search_match:
            try:
                search_data = json.loads(search_match.group(1))
                result = self.search_files(
                    search_data.get("query", ""),
                    search_data.get("path", ".")
                )
                return f"Search results:\n{result}"
            except:
                pass

        return ""

    def run(self, user_request: str) -> str:
        """Run the multi-agent system on a user request"""
        print(f"\n{'='*60}")
        print(f"🎯 User Request: {user_request}")
        print(f"{'='*60}")

        # Step 1: Planner creates a plan
        print(f"\n📋 Planner: Creating execution plan...")
        planner = self.agents["Planner"]
        plan_message = Message(
            sender="User",
            receiver="Planner",
            content=user_request
        )
        plan_response = planner.process_message(plan_message)
        print(f"   {plan_response.content[:500]}...")

        # Extract plan if present
        plan_match = re.search(r'```plan\s*\n?(.*?)\n?```', plan_response.content, re.DOTALL)
        tasks = []
        if plan_match:
            try:
                plan_data = json.loads(plan_match.group(1))
                tasks = plan_data.get("tasks", [])
            except:
                pass

        # Step 2: Execute tasks through appropriate agents
        all_results = []

        if tasks:
            for task in tasks:
                agent_name = task.get("agent", "Coder")
                task_desc = task.get("task", "")

                if agent_name in self.agents:
                    print(f"\n🤖 {agent_name}: Working on - {task_desc[:50]}...")
                    agent = self.agents[agent_name]

                    # Send task to agent
                    task_message = Message(
                        sender="Planner",
                        receiver=agent_name,
                        content=task_desc
                    )
                    response = agent.process_message(task_message)

                    # Process any actions
                    action_result = self.process_agent_actions(response.content)
                    if action_result:
                        print(f"   ⚡ Action executed")
                        response.content += f"\n\n{action_result}"

                    print(f"   ✅ Completed")
                    all_results.append(f"[{agent_name}]: {response.content}")
        else:
            # No structured plan, use Coder directly
            print(f"\n🤖 Coder: Working on request...")
            coder = self.agents["Coder"]
            task_message = Message(
                sender="User",
                receiver="Coder",
                content=user_request
            )
            response = coder.process_message(task_message)
            all_results.append(response.content)

        # Step 3: Synthesize results
        print(f"\n📊 Synthesizing results...")
        final_result = "\n\n---\n\n".join(all_results)

        return final_result

    def chat(self):
        """Interactive chat mode"""
        print("=" * 60)
        print("Multi-Agent System")
        print("Agents: Planner, Coder, Reviewer, Executor, Researcher")
        print("Type 'exit' to quit")
        print("=" * 60)

        while True:
            try:
                user_input = input("\n👤 You: ").strip()

                if not user_input:
                    continue
                if user_input.lower() == 'exit':
                    print("Goodbye!")
                    break

                result = self.run(user_input)
                print(f"\n{'='*60}")
                print("📋 Final Result:")
                print(f"{'='*60}")
                print(result)

            except KeyboardInterrupt:
                print("\nUse 'exit' to quit")
            except Exception as e:
                print(f"Error: {e}")


# ============== MAIN ==============

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Multi-Agent System")
    parser.add_argument("--query", "-q", help="Single query (non-interactive)")
    args = parser.parse_args()

    system = MultiAgentSystem()

    if args.query:
        result = system.run(args.query)
        print(f"\nFinal Result:\n{result}")
    else:
        system.chat()
