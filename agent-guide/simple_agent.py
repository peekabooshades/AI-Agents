#!/usr/bin/env python3
"""
Simple AI Agent from Scratch
No frameworks - pure Python + Ollama
"""

import os
import json
import re
import subprocess
import requests
from typing import Dict, List, Any, Callable
from dataclasses import dataclass


# ============== CONFIGURATION ==============

OLLAMA_URL = "http://localhost:11434"
MODEL = "chitti:latest"  # or "llama3.3:70b", "gpt-oss:120b"


# ============== TOOL DEFINITIONS ==============

@dataclass
class Tool:
    """Definition of a tool the agent can use"""
    name: str
    description: str
    parameters: Dict[str, Any]
    function: Callable


class ToolRegistry:
    """Registry of all available tools"""

    def __init__(self):
        self.tools: Dict[str, Tool] = {}

    def register(self, name: str, description: str, parameters: Dict[str, Any]):
        """Decorator to register a tool"""
        def decorator(func: Callable):
            self.tools[name] = Tool(
                name=name,
                description=description,
                parameters=parameters,
                function=func
            )
            return func
        return decorator

    def get(self, name: str) -> Tool:
        return self.tools.get(name)

    def list_tools(self) -> str:
        """Generate tool descriptions for the prompt"""
        descriptions = []
        for name, tool in self.tools.items():
            params = ", ".join(tool.parameters.get("properties", {}).keys())
            descriptions.append(f"- {name}({params}): {tool.description}")
        return "\n".join(descriptions)

    def execute(self, name: str, params: Dict[str, Any]) -> str:
        """Execute a tool by name"""
        tool = self.get(name)
        if not tool:
            return f"Error: Unknown tool '{name}'"
        try:
            return tool.function(**params)
        except Exception as e:
            return f"Error executing {name}: {str(e)}"


# Create global tool registry
tools = ToolRegistry()


# ============== TOOL IMPLEMENTATIONS ==============

@tools.register(
    name="read_file",
    description="Read the contents of a file",
    parameters={
        "properties": {
            "path": {"type": "string", "description": "Path to the file"}
        },
        "required": ["path"]
    }
)
def read_file(path: str) -> str:
    """Read a file's contents"""
    try:
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
            if len(content) > 5000:
                return content[:5000] + "\n... (truncated)"
            return content
    except FileNotFoundError:
        return f"Error: File not found: {path}"
    except Exception as e:
        return f"Error: {str(e)}"


@tools.register(
    name="write_file",
    description="Write content to a file (creates or overwrites)",
    parameters={
        "properties": {
            "path": {"type": "string", "description": "Path to the file"},
            "content": {"type": "string", "description": "Content to write"}
        },
        "required": ["path", "content"]
    }
)
def write_file(path: str, content: str) -> str:
    """Write content to a file"""
    try:
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        return f"Successfully wrote to {path}"
    except Exception as e:
        return f"Error: {str(e)}"


@tools.register(
    name="run_command",
    description="Execute a shell command",
    parameters={
        "properties": {
            "command": {"type": "string", "description": "The command to run"}
        },
        "required": ["command"]
    }
)
def run_command(command: str) -> str:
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
        return output.strip() or "(no output)"
    except subprocess.TimeoutExpired:
        return "Error: Command timed out"
    except Exception as e:
        return f"Error: {str(e)}"


@tools.register(
    name="list_directory",
    description="List files and folders in a directory",
    parameters={
        "properties": {
            "path": {"type": "string", "description": "Directory path (default: current)"}
        },
        "required": []
    }
)
def list_directory(path: str = ".") -> str:
    """List directory contents"""
    try:
        items = os.listdir(path)
        result = []
        for item in sorted(items):
            full_path = os.path.join(path, item)
            if os.path.isdir(full_path):
                result.append(f"[DIR]  {item}/")
            else:
                size = os.path.getsize(full_path)
                result.append(f"[FILE] {item} ({size} bytes)")
        return "\n".join(result) if result else "(empty directory)"
    except Exception as e:
        return f"Error: {str(e)}"


@tools.register(
    name="search_files",
    description="Search for text in files (like grep)",
    parameters={
        "properties": {
            "pattern": {"type": "string", "description": "Text or regex to search"},
            "path": {"type": "string", "description": "Directory to search in"}
        },
        "required": ["pattern"]
    }
)
def search_files(pattern: str, path: str = ".") -> str:
    """Search for pattern in files"""
    results = []
    regex = re.compile(pattern, re.IGNORECASE)

    for root, dirs, files in os.walk(path):
        # Skip common non-code directories
        dirs[:] = [d for d in dirs if d not in ['.git', 'node_modules', '__pycache__', 'venv']]

        for file in files:
            filepath = os.path.join(root, file)
            try:
                with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                    for i, line in enumerate(f, 1):
                        if regex.search(line):
                            results.append(f"{filepath}:{i}: {line.strip()[:100]}")
                            if len(results) >= 20:
                                return "\n".join(results) + "\n... (more matches)"
            except:
                continue

    return "\n".join(results) if results else "No matches found"


@tools.register(
    name="calculate",
    description="Perform mathematical calculations",
    parameters={
        "properties": {
            "expression": {"type": "string", "description": "Math expression to evaluate"}
        },
        "required": ["expression"]
    }
)
def calculate(expression: str) -> str:
    """Safely evaluate a math expression"""
    try:
        # Only allow safe operations
        allowed = set('0123456789+-*/.() ')
        if not all(c in allowed for c in expression):
            return "Error: Invalid characters in expression"
        result = eval(expression)
        return str(result)
    except Exception as e:
        return f"Error: {str(e)}"


# ============== AGENT CORE ==============

class Agent:
    """Simple AI Agent with tool-use capabilities"""

    def __init__(self, model: str = MODEL):
        self.model = model
        self.conversation_history: List[Dict[str, str]] = []
        self.max_iterations = 10  # Prevent infinite loops

        # System prompt
        self.system_prompt = f"""You are a helpful AI assistant with access to tools.

Available tools:
{tools.list_tools()}

When you need to use a tool, respond with a JSON block like this:
```tool
{{"tool": "tool_name", "params": {{"param1": "value1"}}}}
```

After receiving tool results, analyze them and either:
1. Use another tool if needed
2. Provide your final answer to the user

Be concise and helpful. Think step by step.
Current directory: {os.getcwd()}
"""

    def call_llm(self, messages: List[Dict]) -> str:
        """Call Ollama API"""
        # Build prompt from messages
        prompt_parts = [f"System: {self.system_prompt}"]
        for msg in messages:
            role = msg['role'].capitalize()
            prompt_parts.append(f"{role}: {msg['content']}")
        prompt_parts.append("Assistant:")

        full_prompt = "\n\n".join(prompt_parts)

        try:
            response = requests.post(
                f"{OLLAMA_URL}/api/generate",
                json={
                    "model": self.model,
                    "prompt": full_prompt,
                    "stream": False,
                    "options": {"temperature": 0.7, "num_ctx": 4096}
                },
                timeout=120
            )
            return response.json().get("response", "")
        except Exception as e:
            return f"Error calling LLM: {str(e)}"

    def extract_tool_calls(self, text: str) -> List[Dict]:
        """Extract tool calls from response"""
        tool_calls = []
        pattern = r'```(?:tool|json)\s*\n?(.*?)\n?```'
        matches = re.findall(pattern, text, re.DOTALL)

        for match in matches:
            try:
                data = json.loads(match.strip())
                if 'tool' in data:
                    tool_calls.append(data)
            except:
                continue

        return tool_calls

    def run(self, user_input: str) -> str:
        """Process user input and return response"""
        self.conversation_history.append({
            "role": "user",
            "content": user_input
        })

        iterations = 0
        while iterations < self.max_iterations:
            iterations += 1

            # Get LLM response
            response = self.call_llm(self.conversation_history)
            print(f"\n🤖 Agent: {response[:500]}{'...' if len(response) > 500 else ''}")

            # Check for tool calls
            tool_calls = self.extract_tool_calls(response)

            if not tool_calls:
                # No tools needed, we're done
                self.conversation_history.append({
                    "role": "assistant",
                    "content": response
                })
                return response

            # Execute tools
            tool_results = []
            for call in tool_calls:
                tool_name = call.get("tool")
                params = call.get("params", {})

                print(f"\n⚡ Executing: {tool_name}({params})")
                result = tools.execute(tool_name, params)
                print(f"📋 Result: {result[:200]}{'...' if len(result) > 200 else ''}")

                tool_results.append(f"Tool '{tool_name}' returned:\n{result}")

            # Add results to conversation
            self.conversation_history.append({
                "role": "assistant",
                "content": response
            })
            self.conversation_history.append({
                "role": "tool",
                "content": "\n\n".join(tool_results)
            })

        return "Max iterations reached"

    def chat(self):
        """Interactive chat loop"""
        print("=" * 50)
        print("Simple AI Agent")
        print(f"Model: {self.model}")
        print("Type 'exit' to quit, 'clear' to reset")
        print("=" * 50)

        while True:
            try:
                user_input = input("\n👤 You: ").strip()

                if not user_input:
                    continue
                if user_input.lower() == 'exit':
                    print("Goodbye!")
                    break
                if user_input.lower() == 'clear':
                    self.conversation_history = []
                    print("Conversation cleared.")
                    continue

                self.run(user_input)

            except KeyboardInterrupt:
                print("\nUse 'exit' to quit")
            except Exception as e:
                print(f"Error: {e}")


# ============== MAIN ==============

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Simple AI Agent")
    parser.add_argument("--model", "-m", default=MODEL, help="Ollama model to use")
    parser.add_argument("--query", "-q", help="Single query mode (non-interactive)")
    args = parser.parse_args()

    agent = Agent(model=args.model)

    if args.query:
        result = agent.run(args.query)
        print(f"\nFinal Answer:\n{result}")
    else:
        agent.chat()
