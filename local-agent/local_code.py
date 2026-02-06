#!/usr/bin/env python3
"""
Local Code Agent - Claude Code-like agent using local LLMs
Works 100% offline with Ollama models
"""

import os
import sys
import json
import re
import subprocess
import glob as glob_module
import difflib
import hashlib
from pathlib import Path
from typing import Dict, List, Any, Optional, Callable
from dataclasses import dataclass, field
from datetime import datetime
import requests

# ============== CONFIGURATION ==============

CONFIG = {
    "ollama_url": "http://localhost:11434",
    "default_model": "chitti:latest",
    "max_context_tokens": 8192,
    "max_file_lines": 1000,
    "max_iterations": 15,
    "timeout": 120,
}

# ============== COLORS ==============

class Style:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    ITALIC = "\033[3m"
    UNDERLINE = "\033[4m"

    # Colors
    BLACK = "\033[30m"
    RED = "\033[31m"
    GREEN = "\033[32m"
    YELLOW = "\033[33m"
    BLUE = "\033[34m"
    MAGENTA = "\033[35m"
    CYAN = "\033[36m"
    WHITE = "\033[37m"

    # Bright colors
    BRIGHT_RED = "\033[91m"
    BRIGHT_GREEN = "\033[92m"
    BRIGHT_YELLOW = "\033[93m"
    BRIGHT_BLUE = "\033[94m"
    BRIGHT_MAGENTA = "\033[95m"
    BRIGHT_CYAN = "\033[96m"

    @staticmethod
    def colored(text: str, *styles) -> str:
        return "".join(styles) + text + Style.RESET


# ============== TOOL SYSTEM ==============

@dataclass
class ToolResult:
    """Result from executing a tool"""
    success: bool
    output: str
    error: Optional[str] = None


class Tool:
    """Base class for tools"""
    name: str = ""
    description: str = ""

    def execute(self, **kwargs) -> ToolResult:
        raise NotImplementedError


class ReadTool(Tool):
    """Read file contents"""
    name = "Read"
    description = "Read the contents of a file. Parameters: path (required), offset (optional), limit (optional)"

    def execute(self, path: str, offset: int = 0, limit: int = CONFIG["max_file_lines"]) -> ToolResult:
        try:
            full_path = os.path.abspath(os.path.expanduser(path))

            if not os.path.exists(full_path):
                return ToolResult(False, "", f"File not found: {path}")

            if os.path.isdir(full_path):
                return ToolResult(False, "", f"Path is a directory: {path}")

            with open(full_path, 'r', encoding='utf-8', errors='replace') as f:
                lines = f.readlines()

            total_lines = len(lines)
            start = offset
            end = min(offset + limit, total_lines)

            # Add line numbers like cat -n
            numbered_lines = []
            for i, line in enumerate(lines[start:end], start=start + 1):
                numbered_lines.append(f"{i:6d}\t{line.rstrip()}")

            output = "\n".join(numbered_lines)

            if end < total_lines:
                output += f"\n\n... ({total_lines - end} more lines)"

            return ToolResult(True, output)

        except Exception as e:
            return ToolResult(False, "", str(e))


class WriteTool(Tool):
    """Write content to a file"""
    name = "Write"
    description = "Write content to a file (creates or overwrites). Parameters: path, content"

    def execute(self, path: str, content: str) -> ToolResult:
        try:
            full_path = os.path.abspath(os.path.expanduser(path))
            os.makedirs(os.path.dirname(full_path) or '.', exist_ok=True)

            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(content)

            lines = content.count('\n') + 1
            return ToolResult(True, f"Successfully wrote {lines} lines to {path}")

        except Exception as e:
            return ToolResult(False, "", str(e))


class EditTool(Tool):
    """Edit file by replacing text"""
    name = "Edit"
    description = "Edit a file by replacing old_string with new_string. Parameters: path, old_string, new_string"

    def execute(self, path: str, old_string: str, new_string: str) -> ToolResult:
        try:
            full_path = os.path.abspath(os.path.expanduser(path))

            if not os.path.exists(full_path):
                return ToolResult(False, "", f"File not found: {path}")

            with open(full_path, 'r', encoding='utf-8') as f:
                content = f.read()

            if old_string not in content:
                return ToolResult(False, "", f"String not found in {path}")

            count = content.count(old_string)
            if count > 1:
                return ToolResult(False, "", f"Found {count} occurrences. Provide more context to make it unique.")

            new_content = content.replace(old_string, new_string, 1)

            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(new_content)

            return ToolResult(True, f"Successfully edited {path}")

        except Exception as e:
            return ToolResult(False, "", str(e))


class BashTool(Tool):
    """Execute bash commands"""
    name = "Bash"
    description = "Execute a bash command. Parameters: command, timeout (optional, default 60)"

    DANGEROUS_PATTERNS = [
        r'rm\s+-rf\s+/',
        r'mkfs\.',
        r'>\s*/dev/sd',
        r'dd\s+if=.*/dev/zero',
        r':\(\)\s*\{\s*:\|:\s*&\s*\}\s*;',
    ]

    def execute(self, command: str, timeout: int = 60) -> ToolResult:
        # Safety check
        for pattern in self.DANGEROUS_PATTERNS:
            if re.search(pattern, command):
                return ToolResult(False, "", "Potentially dangerous command blocked")

        try:
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=timeout,
                cwd=os.getcwd()
            )

            output = ""
            if result.stdout:
                output = result.stdout
            if result.stderr:
                output += f"\n[stderr]:\n{result.stderr}" if output else result.stderr
            if result.returncode != 0:
                output += f"\n[exit code: {result.returncode}]"

            return ToolResult(result.returncode == 0, output.strip() or "(no output)")

        except subprocess.TimeoutExpired:
            return ToolResult(False, "", f"Command timed out after {timeout}s")
        except Exception as e:
            return ToolResult(False, "", str(e))


class GlobTool(Tool):
    """Search for files by pattern"""
    name = "Glob"
    description = "Find files matching a glob pattern. Parameters: pattern, path (optional)"

    def execute(self, pattern: str, path: str = ".") -> ToolResult:
        try:
            search_path = os.path.abspath(os.path.expanduser(path))
            full_pattern = os.path.join(search_path, pattern)

            matches = glob_module.glob(full_pattern, recursive=True)
            matches = [os.path.relpath(m, os.getcwd()) for m in matches]
            matches.sort()

            if not matches:
                return ToolResult(True, "No files found matching pattern")

            if len(matches) > 100:
                output = "\n".join(matches[:100])
                output += f"\n\n... and {len(matches) - 100} more files"
            else:
                output = "\n".join(matches)

            return ToolResult(True, output)

        except Exception as e:
            return ToolResult(False, "", str(e))


class GrepTool(Tool):
    """Search file contents"""
    name = "Grep"
    description = "Search for pattern in files. Parameters: pattern, path (optional), include (optional glob)"

    SKIP_DIRS = {'.git', 'node_modules', '__pycache__', 'venv', '.venv', 'dist', 'build'}

    def execute(self, pattern: str, path: str = ".", include: str = None) -> ToolResult:
        try:
            search_path = os.path.abspath(os.path.expanduser(path))
            regex = re.compile(pattern, re.IGNORECASE)
            results = []

            for root, dirs, files in os.walk(search_path):
                # Skip unwanted directories
                dirs[:] = [d for d in dirs if d not in self.SKIP_DIRS]

                for filename in files:
                    # Apply include filter
                    if include and not glob_module.fnmatch.fnmatch(filename, include):
                        continue

                    filepath = os.path.join(root, filename)
                    rel_path = os.path.relpath(filepath, os.getcwd())

                    try:
                        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                            for line_num, line in enumerate(f, 1):
                                if regex.search(line):
                                    results.append(f"{rel_path}:{line_num}: {line.strip()[:100]}")
                                    if len(results) >= 50:
                                        break
                    except:
                        continue

                    if len(results) >= 50:
                        break

                if len(results) >= 50:
                    break

            if not results:
                return ToolResult(True, "No matches found")

            output = "\n".join(results)
            if len(results) >= 50:
                output += "\n\n... (showing first 50 matches)"

            return ToolResult(True, output)

        except Exception as e:
            return ToolResult(False, "", str(e))


class ListTool(Tool):
    """List directory contents"""
    name = "List"
    description = "List files and directories. Parameters: path (optional)"

    def execute(self, path: str = ".") -> ToolResult:
        try:
            full_path = os.path.abspath(os.path.expanduser(path))

            if not os.path.exists(full_path):
                return ToolResult(False, "", f"Path not found: {path}")

            if not os.path.isdir(full_path):
                return ToolResult(False, "", f"Not a directory: {path}")

            items = os.listdir(full_path)
            dirs = []
            files = []

            for item in sorted(items):
                item_path = os.path.join(full_path, item)
                if os.path.isdir(item_path):
                    dirs.append(f"📁 {item}/")
                else:
                    size = os.path.getsize(item_path)
                    if size < 1024:
                        size_str = f"{size} B"
                    elif size < 1024 * 1024:
                        size_str = f"{size/1024:.1f} KB"
                    else:
                        size_str = f"{size/(1024*1024):.1f} MB"
                    files.append(f"📄 {item} ({size_str})")

            output = "\n".join(dirs + files) if (dirs or files) else "(empty directory)"
            return ToolResult(True, output)

        except Exception as e:
            return ToolResult(False, "", str(e))


# ============== TOOL REGISTRY ==============

class ToolRegistry:
    """Registry of all available tools"""

    def __init__(self):
        self.tools: Dict[str, Tool] = {}
        self._register_default_tools()

    def _register_default_tools(self):
        """Register built-in tools"""
        for tool_class in [ReadTool, WriteTool, EditTool, BashTool, GlobTool, GrepTool, ListTool]:
            tool = tool_class()
            self.tools[tool.name.lower()] = tool

    def get(self, name: str) -> Optional[Tool]:
        return self.tools.get(name.lower())

    def list_tools(self) -> str:
        """Generate tool descriptions for the prompt"""
        descriptions = []
        for name, tool in self.tools.items():
            descriptions.append(f"- **{tool.name}**: {tool.description}")
        return "\n".join(descriptions)

    def execute(self, name: str, params: Dict[str, Any]) -> ToolResult:
        """Execute a tool by name"""
        tool = self.get(name)
        if not tool:
            return ToolResult(False, "", f"Unknown tool: {name}")
        return tool.execute(**params)


# ============== AGENT ==============

class LocalCodeAgent:
    """Local Code Agent - Claude Code-like assistant using Ollama"""

    def __init__(self, model: str = None):
        self.model = model or CONFIG["default_model"]
        self.ollama_url = CONFIG["ollama_url"]
        self.tools = ToolRegistry()
        self.conversation: List[Dict[str, str]] = []
        self.working_dir = os.getcwd()

        self.system_prompt = self._build_system_prompt()

    def _build_system_prompt(self) -> str:
        return f"""You are Local Code, an AI coding assistant running locally. You help users with software engineering tasks.

## Available Tools

{self.tools.list_tools()}

## How to Use Tools

When you need to use a tool, respond with a JSON block:
```tool
{{"tool": "ToolName", "params": {{"param1": "value1", "param2": "value2"}}}}
```

## Guidelines

1. **Read before editing**: Always read a file before modifying it
2. **Be concise**: Explain what you're doing briefly
3. **Use tools appropriately**: Don't guess file contents - read them
4. **Handle errors**: If a tool fails, explain and try alternatives
5. **One step at a time**: For complex tasks, break them into steps

## Current Context

- Working directory: {self.working_dir}
- Date: {datetime.now().strftime("%Y-%m-%d %H:%M")}
"""

    def _call_ollama(self, messages: List[Dict]) -> str:
        """Call Ollama API with streaming"""
        # Build prompt
        prompt_parts = [f"System:\n{self.system_prompt}"]

        for msg in messages:
            role = msg["role"].capitalize()
            content = msg["content"]
            prompt_parts.append(f"\n{role}:\n{content}")

        prompt_parts.append("\nAssistant:")
        full_prompt = "\n".join(prompt_parts)

        try:
            response = requests.post(
                f"{self.ollama_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": full_prompt,
                    "stream": True,
                    "options": {
                        "temperature": 0.7,
                        "num_ctx": CONFIG["max_context_tokens"],
                    }
                },
                stream=True,
                timeout=CONFIG["timeout"]
            )

            full_response = ""
            print(Style.colored("", Style.BRIGHT_GREEN), end="")

            for line in response.iter_lines():
                if line:
                    try:
                        data = json.loads(line)
                        if "response" in data:
                            chunk = data["response"]
                            full_response += chunk
                            print(chunk, end="", flush=True)
                        if data.get("done", False):
                            break
                    except json.JSONDecodeError:
                        continue

            print(Style.RESET)
            return full_response

        except requests.exceptions.Timeout:
            return "Error: Request timed out"
        except requests.exceptions.ConnectionError:
            return "Error: Cannot connect to Ollama. Make sure it's running (ollama serve)"
        except Exception as e:
            return f"Error: {str(e)}"

    def _extract_tool_calls(self, response: str) -> List[Dict]:
        """Extract tool calls from response"""
        tool_calls = []
        pattern = r'```(?:tool|json)\s*\n?(.*?)\n?```'
        matches = re.findall(pattern, response, re.DOTALL)

        for match in matches:
            try:
                data = json.loads(match.strip())
                if "tool" in data:
                    tool_calls.append(data)
            except json.JSONDecodeError:
                continue

        return tool_calls

    def _execute_tools(self, tool_calls: List[Dict]) -> str:
        """Execute tool calls and return results"""
        results = []

        for call in tool_calls:
            tool_name = call.get("tool", "")
            params = call.get("params", {})

            print(f"\n{Style.colored('⚡ Tool:', Style.BRIGHT_YELLOW)} {tool_name}")
            if params:
                param_str = json.dumps(params, indent=2)
                for line in param_str.split('\n')[:5]:
                    print(f"   {Style.DIM}{line}{Style.RESET}")

            result = self.tools.execute(tool_name, params)

            if result.success:
                print(f"   {Style.colored('✓', Style.BRIGHT_GREEN)} Success")
                # Show preview of result
                preview = result.output[:200]
                if len(result.output) > 200:
                    preview += "..."
                for line in preview.split('\n')[:5]:
                    print(f"   {Style.DIM}{line}{Style.RESET}")
            else:
                print(f"   {Style.colored('✗', Style.BRIGHT_RED)} {result.error}")

            results.append({
                "tool": tool_name,
                "success": result.success,
                "output": result.output if result.success else result.error
            })

        return "\n\n".join([
            f"Tool '{r['tool']}' {'succeeded' if r['success'] else 'failed'}:\n{r['output']}"
            for r in results
        ])

    def chat(self, user_input: str) -> str:
        """Process user input and return response"""
        self.conversation.append({
            "role": "user",
            "content": user_input
        })

        iterations = 0
        while iterations < CONFIG["max_iterations"]:
            iterations += 1

            # Get LLM response
            response = self._call_ollama(self.conversation)

            # Extract tool calls
            tool_calls = self._extract_tool_calls(response)

            if not tool_calls:
                # No tools needed, we're done
                self.conversation.append({
                    "role": "assistant",
                    "content": response
                })
                return response

            # Execute tools
            tool_results = self._execute_tools(tool_calls)

            # Add to conversation
            self.conversation.append({
                "role": "assistant",
                "content": response
            })
            self.conversation.append({
                "role": "tool",
                "content": tool_results
            })

            print(f"\n{Style.colored('Continuing...', Style.DIM)}\n")

        return "Maximum iterations reached"

    def run(self):
        """Main interactive loop"""
        self._print_banner()

        if not self._check_ollama():
            print(Style.colored("Error: Cannot connect to Ollama", Style.BRIGHT_RED))
            print(f"Make sure Ollama is running: {Style.BOLD}ollama serve{Style.RESET}")
            return

        print(Style.colored("✓ Connected to Ollama", Style.BRIGHT_GREEN))
        print(Style.colored(f"  Model: {self.model}", Style.DIM))
        print(Style.colored(f"  Working directory: {self.working_dir}", Style.DIM))
        print()

        while True:
            try:
                user_input = input(f"{Style.BOLD}{Style.BRIGHT_BLUE}You ❯{Style.RESET} ").strip()

                if not user_input:
                    continue

                # Handle commands
                if user_input.startswith('/'):
                    if not self._handle_command(user_input):
                        break
                    continue

                if user_input.lower() in ['exit', 'quit']:
                    print(Style.colored("\nGoodbye! 👋", Style.BRIGHT_CYAN))
                    break

                # Process chat
                print(f"\n{Style.BOLD}{Style.BRIGHT_GREEN}Agent ❯{Style.RESET} ", end="")
                self.chat(user_input)
                print()

            except KeyboardInterrupt:
                print(Style.colored("\n(Use 'exit' or /quit to leave)", Style.DIM))
            except EOFError:
                break

    def _print_banner(self):
        """Print welcome banner"""
        banner = f"""
{Style.BRIGHT_CYAN}{Style.BOLD}
  ╦  ╔═╗╔═╗╔═╗╦    ╔═╗╔═╗╔╦╗╔═╗
  ║  ║ ║║  ╠═╣║    ║  ║ ║ ║║║╣
  ╩═╝╚═╝╚═╝╩ ╩╩═╝  ╚═╝╚═╝═╩╝╚═╝
{Style.RESET}
{Style.DIM}  Local AI Coding Agent • Powered by Ollama
  Type /help for commands • exit to quit{Style.RESET}
"""
        print(banner)

    def _check_ollama(self) -> bool:
        """Check if Ollama is running"""
        try:
            response = requests.get(f"{self.ollama_url}/api/tags", timeout=5)
            return response.status_code == 200
        except:
            return False

    def _handle_command(self, command: str) -> bool:
        """Handle slash commands. Returns False to exit."""
        cmd = command.lower().strip()

        if cmd in ['/exit', '/quit']:
            print(Style.colored("\nGoodbye! 👋", Style.BRIGHT_CYAN))
            return False

        elif cmd == '/help':
            print(f"""
{Style.BOLD}Commands:{Style.RESET}
  /help          Show this help
  /clear         Clear conversation history
  /model <name>  Switch to a different model
  /models        List available models
  /cd <path>     Change working directory
  /pwd           Show current directory
  /tools         List available tools
  /exit          Exit the agent
""")

        elif cmd == '/clear':
            self.conversation = []
            print(Style.colored("Conversation cleared.", Style.BRIGHT_GREEN))

        elif cmd == '/pwd':
            print(Style.colored(self.working_dir, Style.BRIGHT_CYAN))

        elif cmd.startswith('/cd '):
            new_path = command[4:].strip()
            full_path = os.path.abspath(os.path.expanduser(new_path))
            if os.path.isdir(full_path):
                self.working_dir = full_path
                os.chdir(full_path)
                print(Style.colored(f"Changed to: {full_path}", Style.BRIGHT_GREEN))
            else:
                print(Style.colored(f"Not a directory: {new_path}", Style.BRIGHT_RED))

        elif cmd == '/models':
            try:
                response = requests.get(f"{self.ollama_url}/api/tags")
                models = response.json().get("models", [])
                print(f"\n{Style.BOLD}Available Models:{Style.RESET}")
                for m in models:
                    current = " (current)" if m["name"] == self.model else ""
                    size_gb = m["size"] / (1024**3)
                    print(f"  • {m['name']} ({size_gb:.1f} GB){current}")
                print()
            except:
                print(Style.colored("Could not fetch models", Style.BRIGHT_RED))

        elif cmd.startswith('/model '):
            new_model = command[7:].strip()
            self.model = new_model
            print(Style.colored(f"Switched to: {new_model}", Style.BRIGHT_GREEN))

        elif cmd == '/tools':
            print(f"\n{Style.BOLD}Available Tools:{Style.RESET}")
            for name, tool in self.tools.tools.items():
                print(f"  • {Style.BRIGHT_CYAN}{tool.name}{Style.RESET}: {tool.description}")
            print()

        else:
            print(Style.colored(f"Unknown command: {cmd}", Style.BRIGHT_RED))

        return True


# ============== MAIN ==============

def main():
    import argparse
    parser = argparse.ArgumentParser(
        description="Local Code Agent - Claude Code-like assistant using local LLMs"
    )
    parser.add_argument(
        "--model", "-m",
        default=CONFIG["default_model"],
        help=f"Ollama model to use (default: {CONFIG['default_model']})"
    )
    parser.add_argument(
        "--query", "-q",
        help="Run a single query (non-interactive mode)"
    )
    args = parser.parse_args()

    agent = LocalCodeAgent(model=args.model)

    if args.query:
        print(f"Query: {args.query}\n")
        result = agent.chat(args.query)
        print(f"\n{result}")
    else:
        agent.run()


if __name__ == "__main__":
    main()
