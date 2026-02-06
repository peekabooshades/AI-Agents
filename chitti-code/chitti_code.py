#!/usr/bin/env python3
"""
Chitti Code - Local AI Coding Agent (Like Claude Code)
Works 100% offline with Ollama models
"""

import os
import sys
import json
import subprocess
import glob as glob_module
import re
import requests
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime

# ANSI colors
class Colors:
    RESET = "\033[0m"
    BOLD = "\033[1m"
    DIM = "\033[2m"
    RED = "\033[91m"
    GREEN = "\033[92m"
    YELLOW = "\033[93m"
    BLUE = "\033[94m"
    MAGENTA = "\033[95m"
    CYAN = "\033[96m"
    WHITE = "\033[97m"

class ChittiCode:
    def __init__(self, model: str = "chitti:latest", ollama_url: str = "http://localhost:11434"):
        self.model = model
        self.ollama_url = ollama_url
        self.conversation_history: List[Dict[str, str]] = []
        self.working_dir = os.getcwd()
        self.max_file_lines = 500

        # System prompt for the coding agent
        self.system_prompt = """You are Chitti Code, an advanced AI coding assistant running locally. You help users with software engineering tasks.

You have access to these tools:

1. **read_file(path)** - Read contents of a file
2. **write_file(path, content)** - Write content to a file
3. **edit_file(path, old_text, new_text)** - Replace text in a file
4. **run_bash(command)** - Execute a bash command
5. **search_files(pattern, path)** - Search for files matching a glob pattern
6. **search_content(regex, path)** - Search file contents with regex (like grep)
7. **list_dir(path)** - List directory contents

When you need to use a tool, respond with a JSON block like this:
```tool
{{"tool": "tool_name", "params": {{"param1": "value1"}}}}
```

After receiving tool results, analyze them and continue helping the user.

Guidelines:
- Always read files before editing them
- Be concise but thorough
- Explain what you're doing
- Handle errors gracefully
- For complex tasks, break them into steps

Current working directory: {cwd}
"""

    def print_banner(self):
        """Print welcome banner"""
        banner = f"""
{Colors.CYAN}{Colors.BOLD}
   _____ _     _ _   _   _    _____          _
  / ____| |   (_) | | | (_)  / ____|        | |
 | |    | |__  _| |_| |_ _  | |     ___   __| | ___
 | |    | '_ \| | __| __| | | |    / _ \ / _` |/ _ \\
 | |____| | | | | |_| |_| | | |___| (_) | (_| |  __/
  \_____|_| |_|_|\__|\__|_|  \_____\___/ \__,_|\___|
{Colors.RESET}
{Colors.DIM}  Local AI Coding Agent - Powered by Ollama{Colors.RESET}
{Colors.DIM}  Model: {self.model} | Type 'exit' to quit | '/help' for commands{Colors.RESET}
"""
        print(banner)

    def check_ollama(self) -> bool:
        """Check if Ollama is running"""
        try:
            response = requests.get(f"{self.ollama_url}/api/tags", timeout=5)
            return response.status_code == 200
        except:
            return False

    # ============== TOOLS ==============

    def tool_read_file(self, path: str) -> str:
        """Read a file's contents"""
        try:
            full_path = os.path.join(self.working_dir, path) if not os.path.isabs(path) else path
            with open(full_path, 'r', encoding='utf-8', errors='ignore') as f:
                lines = f.readlines()
                if len(lines) > self.max_file_lines:
                    content = ''.join(lines[:self.max_file_lines])
                    return f"{content}\n\n... (truncated, showing first {self.max_file_lines} of {len(lines)} lines)"
                return ''.join(lines)
        except FileNotFoundError:
            return f"Error: File not found: {path}"
        except Exception as e:
            return f"Error reading file: {str(e)}"

    def tool_write_file(self, path: str, content: str) -> str:
        """Write content to a file"""
        try:
            full_path = os.path.join(self.working_dir, path) if not os.path.isabs(path) else path
            os.makedirs(os.path.dirname(full_path) or '.', exist_ok=True)
            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(content)
            return f"Successfully wrote to {path}"
        except Exception as e:
            return f"Error writing file: {str(e)}"

    def tool_edit_file(self, path: str, old_text: str, new_text: str) -> str:
        """Edit a file by replacing text"""
        try:
            full_path = os.path.join(self.working_dir, path) if not os.path.isabs(path) else path
            with open(full_path, 'r', encoding='utf-8') as f:
                content = f.read()

            if old_text not in content:
                return f"Error: Could not find the specified text in {path}"

            count = content.count(old_text)
            if count > 1:
                return f"Error: Found {count} occurrences. Please provide more context to make it unique."

            new_content = content.replace(old_text, new_text, 1)
            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(new_content)
            return f"Successfully edited {path}"
        except FileNotFoundError:
            return f"Error: File not found: {path}"
        except Exception as e:
            return f"Error editing file: {str(e)}"

    def tool_run_bash(self, command: str) -> str:
        """Execute a bash command"""
        try:
            # Safety check for dangerous commands
            dangerous = ['rm -rf /', 'mkfs', ':(){:|:&};:', '> /dev/sda']
            if any(d in command for d in dangerous):
                return "Error: Potentially dangerous command blocked"

            result = subprocess.run(
                command,
                shell=True,
                cwd=self.working_dir,
                capture_output=True,
                text=True,
                timeout=60
            )

            output = ""
            if result.stdout:
                output += result.stdout
            if result.stderr:
                output += f"\n[stderr]: {result.stderr}"
            if result.returncode != 0:
                output += f"\n[exit code: {result.returncode}]"

            return output.strip() or "(no output)"
        except subprocess.TimeoutExpired:
            return "Error: Command timed out after 60 seconds"
        except Exception as e:
            return f"Error running command: {str(e)}"

    def tool_search_files(self, pattern: str, path: str = ".") -> str:
        """Search for files matching a glob pattern"""
        try:
            search_path = os.path.join(self.working_dir, path) if not os.path.isabs(path) else path
            full_pattern = os.path.join(search_path, pattern)
            matches = glob_module.glob(full_pattern, recursive=True)

            # Make paths relative
            matches = [os.path.relpath(m, self.working_dir) for m in matches]

            if not matches:
                return "No files found matching pattern"

            if len(matches) > 50:
                return '\n'.join(matches[:50]) + f"\n... and {len(matches) - 50} more files"
            return '\n'.join(matches)
        except Exception as e:
            return f"Error searching files: {str(e)}"

    def tool_search_content(self, regex: str, path: str = ".") -> str:
        """Search file contents with regex (like grep)"""
        try:
            search_path = os.path.join(self.working_dir, path) if not os.path.isabs(path) else path
            results = []
            pattern = re.compile(regex, re.IGNORECASE)

            for root, dirs, files in os.walk(search_path):
                # Skip common non-code directories
                dirs[:] = [d for d in dirs if d not in ['.git', 'node_modules', '__pycache__', 'venv', '.venv']]

                for file in files:
                    filepath = os.path.join(root, file)
                    try:
                        with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                            for i, line in enumerate(f, 1):
                                if pattern.search(line):
                                    rel_path = os.path.relpath(filepath, self.working_dir)
                                    results.append(f"{rel_path}:{i}: {line.strip()}")
                                    if len(results) >= 50:
                                        break
                    except:
                        continue

                    if len(results) >= 50:
                        break
                if len(results) >= 50:
                    break

            if not results:
                return "No matches found"
            return '\n'.join(results)
        except Exception as e:
            return f"Error searching content: {str(e)}"

    def tool_list_dir(self, path: str = ".") -> str:
        """List directory contents"""
        try:
            full_path = os.path.join(self.working_dir, path) if not os.path.isabs(path) else path
            items = os.listdir(full_path)

            dirs = []
            files = []
            for item in sorted(items):
                item_path = os.path.join(full_path, item)
                if os.path.isdir(item_path):
                    dirs.append(f"📁 {item}/")
                else:
                    size = os.path.getsize(item_path)
                    size_str = self._format_size(size)
                    files.append(f"📄 {item} ({size_str})")

            return '\n'.join(dirs + files) if (dirs or files) else "(empty directory)"
        except FileNotFoundError:
            return f"Error: Directory not found: {path}"
        except Exception as e:
            return f"Error listing directory: {str(e)}"

    def _format_size(self, size: int) -> str:
        """Format file size"""
        for unit in ['B', 'KB', 'MB', 'GB']:
            if size < 1024:
                return f"{size:.1f}{unit}"
            size /= 1024
        return f"{size:.1f}TB"

    def execute_tool(self, tool_name: str, params: Dict[str, Any]) -> str:
        """Execute a tool and return the result"""
        tools = {
            'read_file': lambda: self.tool_read_file(params.get('path', '')),
            'write_file': lambda: self.tool_write_file(params.get('path', ''), params.get('content', '')),
            'edit_file': lambda: self.tool_edit_file(params.get('path', ''), params.get('old_text', ''), params.get('new_text', '')),
            'run_bash': lambda: self.tool_run_bash(params.get('command', '')),
            'search_files': lambda: self.tool_search_files(params.get('pattern', ''), params.get('path', '.')),
            'search_content': lambda: self.tool_search_content(params.get('regex', ''), params.get('path', '.')),
            'list_dir': lambda: self.tool_list_dir(params.get('path', '.')),
        }

        if tool_name not in tools:
            return f"Error: Unknown tool '{tool_name}'"

        return tools[tool_name]()

    def extract_tool_calls(self, response: str) -> List[Dict]:
        """Extract tool calls from the response"""
        tool_calls = []
        # Match ```tool ... ``` or ```json ... ``` blocks
        pattern = r'```(?:tool|json)\s*\n?(.*?)\n?```'
        matches = re.findall(pattern, response, re.DOTALL)

        for match in matches:
            try:
                tool_data = json.loads(match.strip())
                if 'tool' in tool_data:
                    tool_calls.append(tool_data)
            except json.JSONDecodeError:
                continue

        return tool_calls

    def call_ollama(self, messages: List[Dict]) -> str:
        """Call Ollama API"""
        try:
            # Build the prompt from messages
            prompt_parts = []
            for msg in messages:
                role = msg['role']
                content = msg['content']
                if role == 'system':
                    prompt_parts.append(f"System: {content}")
                elif role == 'user':
                    prompt_parts.append(f"User: {content}")
                elif role == 'assistant':
                    prompt_parts.append(f"Assistant: {content}")
                elif role == 'tool':
                    prompt_parts.append(f"Tool Result: {content}")

            prompt_parts.append("Assistant:")
            full_prompt = '\n\n'.join(prompt_parts)

            response = requests.post(
                f"{self.ollama_url}/api/generate",
                json={
                    "model": self.model,
                    "prompt": full_prompt,
                    "stream": True,
                    "options": {
                        "temperature": 0.7,
                        "num_ctx": 8192,
                    }
                },
                stream=True,
                timeout=300
            )

            full_response = ""
            print(f"{Colors.GREEN}", end="", flush=True)

            for line in response.iter_lines():
                if line:
                    try:
                        data = json.loads(line)
                        if 'response' in data:
                            chunk = data['response']
                            full_response += chunk
                            print(chunk, end="", flush=True)
                        if data.get('done', False):
                            break
                    except json.JSONDecodeError:
                        continue

            print(f"{Colors.RESET}")
            return full_response

        except requests.exceptions.Timeout:
            return "Error: Request timed out"
        except requests.exceptions.ConnectionError:
            return "Error: Could not connect to Ollama. Make sure it's running."
        except Exception as e:
            return f"Error: {str(e)}"

    def process_response(self, response: str) -> str:
        """Process response and execute any tool calls"""
        tool_calls = self.extract_tool_calls(response)

        if not tool_calls:
            return response

        # Execute tools and collect results
        tool_results = []
        for tool_call in tool_calls:
            tool_name = tool_call.get('tool')
            params = tool_call.get('params', {})

            print(f"\n{Colors.YELLOW}⚡ Executing: {tool_name}{Colors.RESET}")
            if params:
                print(f"{Colors.DIM}   Parameters: {json.dumps(params, indent=2)}{Colors.RESET}")

            result = self.execute_tool(tool_name, params)

            # Truncate long results
            if len(result) > 2000:
                result = result[:2000] + "\n... (truncated)"

            print(f"{Colors.CYAN}   Result:{Colors.RESET}")
            for line in result.split('\n')[:20]:
                print(f"   {line}")
            if result.count('\n') > 20:
                print(f"   ... ({result.count(chr(10)) - 20} more lines)")

            tool_results.append({
                'tool': tool_name,
                'result': result
            })

        # Add tool results to conversation and get follow-up
        self.conversation_history.append({
            'role': 'assistant',
            'content': response
        })

        tool_result_text = "\n\n".join([
            f"Tool '{r['tool']}' returned:\n{r['result']}"
            for r in tool_results
        ])

        self.conversation_history.append({
            'role': 'tool',
            'content': tool_result_text
        })

        print(f"\n{Colors.GREEN}", end="")

        # Get follow-up response
        messages = [{'role': 'system', 'content': self.system_prompt.format(cwd=self.working_dir)}]
        messages.extend(self.conversation_history)

        follow_up = self.call_ollama(messages)

        # Recursively process any new tool calls
        return self.process_response(follow_up)

    def chat(self, user_input: str) -> str:
        """Process user input and return response"""
        self.conversation_history.append({
            'role': 'user',
            'content': user_input
        })

        messages = [{'role': 'system', 'content': self.system_prompt.format(cwd=self.working_dir)}]
        messages.extend(self.conversation_history)

        response = self.call_ollama(messages)
        final_response = self.process_response(response)

        self.conversation_history.append({
            'role': 'assistant',
            'content': final_response
        })

        return final_response

    def handle_command(self, command: str) -> bool:
        """Handle special commands. Returns True if should continue, False to exit."""
        cmd = command.lower().strip()

        if cmd in ['exit', 'quit', '/exit', '/quit']:
            print(f"\n{Colors.CYAN}Goodbye! 👋{Colors.RESET}\n")
            return False

        elif cmd in ['/help', 'help']:
            print(f"""
{Colors.BOLD}Chitti Code Commands:{Colors.RESET}
  /help          - Show this help
  /clear         - Clear conversation history
  /model <name>  - Switch to a different model
  /models        - List available models
  /cd <path>     - Change working directory
  /pwd           - Show current directory
  exit           - Exit Chitti Code
""")

        elif cmd == '/clear':
            self.conversation_history = []
            print(f"{Colors.GREEN}Conversation cleared.{Colors.RESET}")

        elif cmd == '/pwd':
            print(f"{Colors.CYAN}{self.working_dir}{Colors.RESET}")

        elif cmd.startswith('/cd '):
            new_path = command[4:].strip()
            if os.path.isabs(new_path):
                full_path = new_path
            else:
                full_path = os.path.join(self.working_dir, new_path)

            if os.path.isdir(full_path):
                self.working_dir = os.path.abspath(full_path)
                print(f"{Colors.GREEN}Changed to: {self.working_dir}{Colors.RESET}")
            else:
                print(f"{Colors.RED}Directory not found: {new_path}{Colors.RESET}")

        elif cmd == '/models':
            try:
                response = requests.get(f"{self.ollama_url}/api/tags")
                models = response.json().get('models', [])
                print(f"\n{Colors.BOLD}Available Models:{Colors.RESET}")
                for m in models:
                    current = " (current)" if m['name'] == self.model else ""
                    size_gb = m['size'] / (1024**3)
                    print(f"  • {m['name']} ({size_gb:.1f} GB){current}")
                print()
            except:
                print(f"{Colors.RED}Could not fetch models{Colors.RESET}")

        elif cmd.startswith('/model '):
            new_model = command[7:].strip()
            self.model = new_model
            print(f"{Colors.GREEN}Switched to model: {new_model}{Colors.RESET}")

        else:
            return None  # Not a command, process as chat

        return True

    def run(self):
        """Main loop"""
        self.print_banner()

        # Check Ollama
        if not self.check_ollama():
            print(f"{Colors.RED}Error: Cannot connect to Ollama at {self.ollama_url}")
            print(f"Please start Ollama with: ollama serve{Colors.RESET}")
            return

        print(f"{Colors.GREEN}✓ Connected to Ollama{Colors.RESET}")
        print(f"{Colors.DIM}Working directory: {self.working_dir}{Colors.RESET}\n")

        while True:
            try:
                user_input = input(f"{Colors.BOLD}{Colors.BLUE}You ❯{Colors.RESET} ").strip()

                if not user_input:
                    continue

                # Check for commands
                result = self.handle_command(user_input)
                if result is False:
                    break
                elif result is True:
                    continue

                # Process as chat
                print(f"\n{Colors.BOLD}{Colors.GREEN}Chitti ❯{Colors.RESET} ", end="")
                self.chat(user_input)
                print()

            except KeyboardInterrupt:
                print(f"\n{Colors.YELLOW}Use 'exit' to quit{Colors.RESET}")
            except EOFError:
                break


def main():
    import argparse
    parser = argparse.ArgumentParser(description='Chitti Code - Local AI Coding Agent')
    parser.add_argument('--model', '-m', default='chitti:latest', help='Ollama model to use')
    parser.add_argument('--url', '-u', default='http://localhost:11434', help='Ollama API URL')
    args = parser.parse_args()

    agent = ChittiCode(model=args.model, ollama_url=args.url)
    agent.run()


if __name__ == '__main__':
    main()
