# AI-Agents

**Local AI Agents that work 100% offline** - Powered by Ollama

Created by **Surya** | No internet required after setup

---

## 🚀 Projects

### 1. Surya AI (Web UI Agent)
A beautiful web-based AI coding agent with a modern dark theme interface.

```bash
cd surya-agent
./start.sh
# Open http://localhost:5000
```

**Features:**
- 🎨 Modern Web Interface
- 📁 File Operations (Read, Write, Edit)
- ⚡ Execute Shell Commands
- 🔍 Code Search (Glob, Grep)
- 💬 Streaming Responses
- 🔄 Switch Models On-the-fly

---

### 2. Chitti Code (CLI Agent)
A Claude Code-like CLI agent for terminal lovers.

```bash
cd chitti-code
python3 chitti_code.py
```

**Features:**
- Terminal-based interface
- All file operations
- Bash execution
- Code search

---

### 3. Local Code (Advanced CLI)
A professional CLI agent with more tools and features.

```bash
cd local-agent
python3 local_code.py
```

---

### 4. Agent Guide
Complete guide and examples for building your own AI agents.

```bash
cd agent-guide
# Read AGENT_BUILDING_GUIDE.md
# Run examples:
python3 simple_agent.py
python3 langchain_agent.py
python3 multi_agent.py
```

---

## 📋 Requirements

### Hardware
- RAM: 16 GB minimum (32 GB+ recommended)
- Storage: 50+ GB for models
- GPU: Optional but speeds up inference

### Software
```bash
# 1. Install Ollama
curl -fsSL https://ollama.ai/install.sh | sh

# 2. Pull a model
ollama pull chitti      # Custom model (if available)
ollama pull llama3.3:70b  # Or use Llama
ollama pull gpt-oss:120b  # Or GPT-OSS

# 3. Install Python dependencies
pip3 install requests flask flask-cors pydantic rich
```

---

## 🔧 Setup

### Step 1: Clone the repo
```bash
git clone https://github.com/peekabooshades/AI-Agents.git
cd AI-Agents
```

### Step 2: Start Ollama
```bash
ollama serve
```

### Step 3: Run an agent
```bash
# Web UI
cd surya-agent && ./start.sh

# Or CLI
cd chitti-code && python3 chitti_code.py
```

---

## 🌐 Works 100% Offline

All agents use **Ollama** for local LLM inference:
- No API keys needed
- No internet required (after model download)
- Your code stays private
- Fast local inference

---

## 📁 Project Structure

```
AI-Agents/
├── surya-agent/           # Web UI Agent
│   ├── server.py          # Flask backend
│   ├── start.sh           # Launch script
│   └── templates/
│       └── index.html     # Web interface
│
├── chitti-code/           # CLI Agent
│   ├── chitti_code.py     # Main agent
│   └── chitti             # Launcher
│
├── local-agent/           # Advanced CLI
│   └── local_code.py      # Main agent
│
├── agent-guide/           # Learning Resources
│   ├── AGENT_BUILDING_GUIDE.md
│   ├── simple_agent.py
│   ├── langchain_agent.py
│   └── multi_agent.py
│
└── README.md
```

---

## 🛠 Tools Available

| Tool | Description |
|------|-------------|
| **Read** | Read file contents |
| **Write** | Create/overwrite files |
| **Edit** | Find and replace in files |
| **Bash** | Execute shell commands |
| **Glob** | Find files by pattern |
| **Grep** | Search file contents |
| **List** | List directory contents |

---

## 📝 License

MIT License - Feel free to use and modify!

---

## 🙏 Credits

- **Ollama** - Local LLM inference
- **Flask** - Web framework
- **LangChain** - Agent framework (optional)

---

Made with ❤️ by Surya
