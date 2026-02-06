#!/usr/bin/env python3
"""
Surya AI - Personal AI Coding Agent with Web UI
A local Claude Code-like agent powered by Ollama
"""

import os
import sys
import json
import re
import subprocess
import glob as glob_module
import threading
import queue
from pathlib import Path
from datetime import datetime
from typing import Dict, List, Any, Optional
from dataclasses import dataclass
import requests

# Try to import Flask
try:
    from flask import Flask, render_template, request, jsonify, Response, stream_with_context
    from flask_cors import CORS
except ImportError:
    print("Installing Flask...")
    os.system("pip3 install flask flask-cors")
    from flask import Flask, render_template, request, jsonify, Response, stream_with_context
    from flask_cors import CORS

# ============== CONFIGURATION ==============

CONFIG = {
    "name": "Surya AI",
    "ollama_url": "http://localhost:11434",
    "default_model": "chitti:latest",
    "port": 5000,
    "max_iterations": 15,
}

# ============== TOOL SYSTEM ==============

@dataclass
class ToolResult:
    success: bool
    output: str
    error: Optional[str] = None


class Tools:
    """All available tools for the agent"""

    @staticmethod
    def read_file(path: str, offset: int = 0, limit: int = 500) -> ToolResult:
        """Read file contents"""
        try:
            full_path = os.path.abspath(os.path.expanduser(path))
            if not os.path.exists(full_path):
                return ToolResult(False, "", f"File not found: {path}")

            with open(full_path, 'r', encoding='utf-8', errors='replace') as f:
                lines = f.readlines()

            total = len(lines)
            selected = lines[offset:offset + limit]
            numbered = [f"{i+offset+1:5d} | {line.rstrip()}" for i, line in enumerate(selected)]
            output = "\n".join(numbered)

            if offset + limit < total:
                output += f"\n\n... ({total - offset - limit} more lines)"

            return ToolResult(True, output)
        except Exception as e:
            return ToolResult(False, "", str(e))

    @staticmethod
    def write_file(path: str, content: str) -> ToolResult:
        """Write content to file"""
        try:
            full_path = os.path.abspath(os.path.expanduser(path))
            os.makedirs(os.path.dirname(full_path) or '.', exist_ok=True)
            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(content)
            return ToolResult(True, f"✓ Wrote {len(content)} bytes to {path}")
        except Exception as e:
            return ToolResult(False, "", str(e))

    @staticmethod
    def edit_file(path: str, old_string: str, new_string: str) -> ToolResult:
        """Edit file by replacing text"""
        try:
            full_path = os.path.abspath(os.path.expanduser(path))
            with open(full_path, 'r', encoding='utf-8') as f:
                content = f.read()

            if old_string not in content:
                return ToolResult(False, "", "Text not found in file")

            count = content.count(old_string)
            if count > 1:
                return ToolResult(False, "", f"Found {count} occurrences. Be more specific.")

            new_content = content.replace(old_string, new_string, 1)
            with open(full_path, 'w', encoding='utf-8') as f:
                f.write(new_content)

            return ToolResult(True, f"✓ Edited {path}")
        except Exception as e:
            return ToolResult(False, "", str(e))

    @staticmethod
    def run_bash(command: str, timeout: int = 60) -> ToolResult:
        """Execute bash command"""
        dangerous = ['rm -rf /', 'mkfs', '> /dev/sd', 'dd if=/dev/zero']
        if any(d in command for d in dangerous):
            return ToolResult(False, "", "Dangerous command blocked")

        try:
            result = subprocess.run(
                command, shell=True, capture_output=True,
                text=True, timeout=timeout, cwd=os.getcwd()
            )
            output = result.stdout
            if result.stderr:
                output += f"\n[stderr]: {result.stderr}"
            if result.returncode != 0:
                output += f"\n[exit: {result.returncode}]"
            return ToolResult(result.returncode == 0, output.strip() or "(no output)")
        except subprocess.TimeoutExpired:
            return ToolResult(False, "", f"Timeout after {timeout}s")
        except Exception as e:
            return ToolResult(False, "", str(e))

    @staticmethod
    def list_dir(path: str = ".") -> ToolResult:
        """List directory contents"""
        try:
            full_path = os.path.abspath(os.path.expanduser(path))
            items = os.listdir(full_path)
            result = []

            for item in sorted(items):
                item_path = os.path.join(full_path, item)
                if os.path.isdir(item_path):
                    result.append(f"📁 {item}/")
                else:
                    size = os.path.getsize(item_path)
                    if size < 1024:
                        s = f"{size} B"
                    elif size < 1024*1024:
                        s = f"{size/1024:.1f} KB"
                    else:
                        s = f"{size/1024/1024:.1f} MB"
                    result.append(f"📄 {item} ({s})")

            return ToolResult(True, "\n".join(result) or "(empty)")
        except Exception as e:
            return ToolResult(False, "", str(e))

    @staticmethod
    def search_files(pattern: str, path: str = ".") -> ToolResult:
        """Search for files by glob pattern"""
        try:
            search_path = os.path.abspath(os.path.expanduser(path))
            matches = glob_module.glob(os.path.join(search_path, pattern), recursive=True)
            matches = [os.path.relpath(m) for m in matches][:50]
            return ToolResult(True, "\n".join(matches) or "No matches")
        except Exception as e:
            return ToolResult(False, "", str(e))

    @staticmethod
    def search_content(pattern: str, path: str = ".") -> ToolResult:
        """Search file contents (grep)"""
        try:
            results = []
            regex = re.compile(pattern, re.IGNORECASE)
            skip = {'.git', 'node_modules', '__pycache__', 'venv'}

            for root, dirs, files in os.walk(path):
                dirs[:] = [d for d in dirs if d not in skip]
                for f in files:
                    fp = os.path.join(root, f)
                    try:
                        with open(fp, 'r', encoding='utf-8', errors='ignore') as file:
                            for i, line in enumerate(file, 1):
                                if regex.search(line):
                                    results.append(f"{os.path.relpath(fp)}:{i}: {line.strip()[:80]}")
                                    if len(results) >= 30:
                                        break
                    except:
                        continue
                    if len(results) >= 30:
                        break
                if len(results) >= 30:
                    break

            return ToolResult(True, "\n".join(results) or "No matches")
        except Exception as e:
            return ToolResult(False, "", str(e))


# Tool registry
TOOLS = {
    "read_file": {"fn": Tools.read_file, "desc": "Read file contents", "params": ["path", "offset?", "limit?"]},
    "write_file": {"fn": Tools.write_file, "desc": "Write to file", "params": ["path", "content"]},
    "edit_file": {"fn": Tools.edit_file, "desc": "Edit file (find/replace)", "params": ["path", "old_string", "new_string"]},
    "run_bash": {"fn": Tools.run_bash, "desc": "Run shell command", "params": ["command", "timeout?"]},
    "list_dir": {"fn": Tools.list_dir, "desc": "List directory", "params": ["path?"]},
    "search_files": {"fn": Tools.search_files, "desc": "Find files by pattern", "params": ["pattern", "path?"]},
    "search_content": {"fn": Tools.search_content, "desc": "Search in files (grep)", "params": ["pattern", "path?"]},
}


# ============== AGENT ==============

class SuryaAgent:
    """Surya AI - Personal coding agent"""

    def __init__(self, model: str = None):
        self.model = model or CONFIG["default_model"]
        self.conversation: List[Dict] = []
        self.working_dir = os.getcwd()

    def get_system_prompt(self) -> str:
        tools_desc = "\n".join([
            f"- **{name}**({', '.join(t['params'])}): {t['desc']}"
            for name, t in TOOLS.items()
        ])

        return f"""You are {CONFIG['name']}, a powerful AI coding assistant created for Surya.

## Your Tools

{tools_desc}

## How to Use Tools

When you need to use a tool, output a JSON block:
```tool
{{"tool": "tool_name", "params": {{"param": "value"}}}}
```

## Guidelines

1. Read files before editing them
2. Be concise and helpful
3. Use tools when needed - don't guess file contents
4. Break complex tasks into steps
5. Explain what you're doing

## Context

- Working Directory: {self.working_dir}
- Time: {datetime.now().strftime("%Y-%m-%d %H:%M")}
- Model: {self.model}
"""

    def call_ollama_stream(self, messages: List[Dict]):
        """Call Ollama with streaming"""
        prompt_parts = [f"System:\n{self.get_system_prompt()}"]
        for msg in messages:
            prompt_parts.append(f"\n{msg['role'].capitalize()}:\n{msg['content']}")
        prompt_parts.append("\nAssistant:")

        try:
            response = requests.post(
                f"{CONFIG['ollama_url']}/api/generate",
                json={
                    "model": self.model,
                    "prompt": "\n".join(prompt_parts),
                    "stream": True,
                    "options": {"temperature": 0.7, "num_ctx": 8192}
                },
                stream=True,
                timeout=300
            )

            for line in response.iter_lines():
                if line:
                    try:
                        data = json.loads(line)
                        if "response" in data:
                            yield data["response"]
                        if data.get("done"):
                            break
                    except:
                        continue
        except Exception as e:
            yield f"Error: {str(e)}"

    def extract_tool_calls(self, text: str) -> List[Dict]:
        """Extract tool calls from response"""
        calls = []
        for match in re.findall(r'```(?:tool|json)\s*\n?(.*?)\n?```', text, re.DOTALL):
            try:
                data = json.loads(match.strip())
                if "tool" in data:
                    calls.append(data)
            except:
                continue
        return calls

    def execute_tool(self, name: str, params: Dict) -> Dict:
        """Execute a tool"""
        if name not in TOOLS:
            return {"success": False, "error": f"Unknown tool: {name}"}

        tool = TOOLS[name]
        try:
            result = tool["fn"](**params)
            return {
                "success": result.success,
                "output": result.output if result.success else result.error
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def chat_stream(self, user_input: str):
        """Process input with streaming response"""
        self.conversation.append({"role": "user", "content": user_input})

        iterations = 0
        while iterations < CONFIG["max_iterations"]:
            iterations += 1

            # Stream LLM response
            full_response = ""
            for chunk in self.call_ollama_stream(self.conversation):
                full_response += chunk
                yield {"type": "text", "content": chunk}

            # Check for tool calls
            tool_calls = self.extract_tool_calls(full_response)

            if not tool_calls:
                self.conversation.append({"role": "assistant", "content": full_response})
                yield {"type": "done"}
                return

            # Execute tools
            self.conversation.append({"role": "assistant", "content": full_response})
            tool_results = []

            for call in tool_calls:
                tool_name = call.get("tool", "")
                params = call.get("params", {})

                yield {"type": "tool_start", "tool": tool_name, "params": params}

                result = self.execute_tool(tool_name, params)

                yield {"type": "tool_result", "tool": tool_name, "result": result}

                status = "succeeded" if result["success"] else "failed"
                tool_results.append(f"Tool '{tool_name}' {status}:\n{result['output']}")

            self.conversation.append({"role": "tool", "content": "\n\n".join(tool_results)})

            yield {"type": "continue"}

        yield {"type": "done"}

    def clear(self):
        """Clear conversation"""
        self.conversation = []


# ============== FLASK APP ==============

app = Flask(__name__, static_folder='static', template_folder='templates')
CORS(app)

# Global agent instance
agent = SuryaAgent()


@app.route('/')
def index():
    return render_template('index.html', name=CONFIG['name'])


@app.route('/api/models')
def get_models():
    try:
        response = requests.get(f"{CONFIG['ollama_url']}/api/tags")
        models = response.json().get("models", [])
        return jsonify({
            "models": [{"name": m["name"], "size": m["size"]} for m in models],
            "current": agent.model
        })
    except:
        return jsonify({"models": [], "current": agent.model})


@app.route('/api/model', methods=['POST'])
def set_model():
    data = request.json
    agent.model = data.get("model", CONFIG["default_model"])
    return jsonify({"model": agent.model})


@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.json
    user_input = data.get("message", "")

    def generate():
        for event in agent.chat_stream(user_input):
            yield f"data: {json.dumps(event)}\n\n"

    return Response(
        stream_with_context(generate()),
        mimetype='text/event-stream'
    )


@app.route('/api/clear', methods=['POST'])
def clear():
    agent.clear()
    return jsonify({"status": "cleared"})


@app.route('/api/cwd')
def get_cwd():
    return jsonify({"cwd": agent.working_dir})


@app.route('/api/cwd', methods=['POST'])
def set_cwd():
    data = request.json
    new_path = data.get("path", ".")
    full_path = os.path.abspath(os.path.expanduser(new_path))
    if os.path.isdir(full_path):
        agent.working_dir = full_path
        os.chdir(full_path)
        return jsonify({"cwd": full_path})
    return jsonify({"error": "Not a directory"}), 400


# ============== MAIN ==============

def main():
    import argparse
    parser = argparse.ArgumentParser(description=f"{CONFIG['name']} - AI Coding Agent")
    parser.add_argument("--model", "-m", default=CONFIG["default_model"])
    parser.add_argument("--port", "-p", type=int, default=CONFIG["port"])
    args = parser.parse_args()

    global agent
    agent = SuryaAgent(model=args.model)

    print(f"""
╔═══════════════════════════════════════════════════════════╗
║                                                           ║
║   {CONFIG['name']} - Personal AI Coding Agent                   ║
║                                                           ║
║   Open in browser: http://localhost:{args.port}                ║
║   Model: {args.model:<40}    ║
║                                                           ║
╚═══════════════════════════════════════════════════════════╝
""")

    app.run(host='0.0.0.0', port=args.port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
