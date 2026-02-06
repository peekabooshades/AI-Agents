# Chitti Code

A local AI coding agent that works like Claude Code, powered by Ollama.

## Features

- **100% Local & Offline** - No internet required after setup
- **File Operations** - Read, write, and edit files
- **Bash Execution** - Run shell commands
- **Code Search** - Search files by name or content
- **Multi-turn Conversations** - Context-aware responses
- **Multiple Models** - Use any Ollama model

## Tools Available

| Tool | Description |
|------|-------------|
| `read_file` | Read file contents |
| `write_file` | Create or overwrite files |
| `edit_file` | Replace text in files |
| `run_bash` | Execute bash commands |
| `search_files` | Find files by glob pattern |
| `search_content` | Search file contents (grep) |
| `list_dir` | List directory contents |

## Usage

```bash
# Run with default model (chitti)
./chitti

# Run with specific model
./chitti --model llama3.3:70b

# Run with gpt-oss
./chitti --model gpt-oss:120b
```

## Commands

| Command | Description |
|---------|-------------|
| `/help` | Show help |
| `/clear` | Clear conversation |
| `/model <name>` | Switch model |
| `/models` | List available models |
| `/cd <path>` | Change directory |
| `/pwd` | Show current directory |
| `exit` | Quit |

## Examples

```
You ❯ Read the main.py file and explain what it does

You ❯ Find all Python files in this project

You ❯ Create a new function that calculates fibonacci numbers

You ❯ Run the tests and fix any failures

You ❯ Search for where the API endpoint is defined
```

## Requirements

- Python 3.9+
- Ollama running locally
- `requests` library

## Install

```bash
pip3 install requests
chmod +x chitti
./chitti
```
