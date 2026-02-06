# Complete Guide to Building Local AI Agents

## Table of Contents
1. [What is an AI Agent?](#what-is-an-ai-agent)
2. [Requirements](#requirements)
3. [Architecture Overview](#architecture-overview)
4. [Step-by-Step Guide](#step-by-step-guide)
5. [Frameworks & Tools](#frameworks--tools)
6. [Examples](#examples)

---

## What is an AI Agent?

An AI Agent is a system that can:
- **Perceive** - Understand user input and environment
- **Reason** - Decide what actions to take
- **Act** - Execute actions using tools
- **Learn** - Improve from feedback (optional)

```
┌─────────────────────────────────────────────────────────┐
│                      AI AGENT                           │
├─────────────────────────────────────────────────────────┤
│                                                         │
│   User Input ──► [LLM Brain] ──► Tool Selection         │
│                      │                │                 │
│                      ▼                ▼                 │
│               Reasoning Loop    Tool Execution          │
│                      │                │                 │
│                      ▼                ▼                 │
│               Decision ◄──── Tool Results               │
│                      │                                  │
│                      ▼                                  │
│                  Response ──► User                      │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

### Types of Agents

| Type | Description | Example |
|------|-------------|---------|
| **ReAct** | Reason + Act loop | Claude Code, Chitti Code |
| **Plan & Execute** | Plan first, then execute | AutoGPT |
| **Multi-Agent** | Multiple agents collaborate | CrewAI |
| **Tool-Using** | LLM + external tools | LangChain agents |

---

## Requirements

### Hardware Requirements

| Component | Minimum | Recommended | For Large Models |
|-----------|---------|-------------|------------------|
| RAM | 16 GB | 32 GB | 64+ GB |
| GPU VRAM | 8 GB | 16 GB | 24+ GB |
| Storage | 50 GB | 200 GB | 500+ GB |
| CPU | 4 cores | 8 cores | 16+ cores |

### Software Requirements

```bash
# 1. Python 3.10+ (Required)
python3 --version

# 2. Ollama (For local LLMs)
# Already installed ✓

# 3. Package Manager
pip3 --version

# 4. Git
git --version
```

### Python Libraries

```bash
# Core libraries
pip3 install requests          # HTTP requests
pip3 install pydantic          # Data validation
pip3 install rich              # Beautiful terminal output

# Agent frameworks (choose one or more)
pip3 install langchain         # Popular agent framework
pip3 install langchain-community
pip3 install langgraph         # Stateful agents
pip3 install crewai            # Multi-agent systems
pip3 install autogen           # Microsoft's agent framework

# Optional but useful
pip3 install chromadb          # Vector database for memory
pip3 install sentence-transformers  # Embeddings
pip3 install python-dotenv     # Environment variables
```

---

## Architecture Overview

### Core Components of an Agent

```
┌──────────────────────────────────────────────────────────────┐
│                     AGENT ARCHITECTURE                        │
├──────────────────────────────────────────────────────────────┤
│                                                               │
│  1. LLM (Brain)           - Decision making, reasoning       │
│     └── Ollama/OpenAI     - Natural language understanding   │
│                                                               │
│  2. Tools                  - Actions the agent can take       │
│     ├── File Operations   - Read, write, edit files          │
│     ├── Shell Commands    - Run bash/system commands         │
│     ├── Web Search        - Search the internet              │
│     ├── Code Execution    - Run Python/JS code               │
│     └── Custom Tools      - Your own functions               │
│                                                               │
│  3. Memory                 - Context and history              │
│     ├── Short-term        - Conversation history             │
│     ├── Long-term         - Vector DB (ChromaDB, FAISS)      │
│     └── Episodic          - Past experiences                 │
│                                                               │
│  4. Prompt Engineering     - System prompts, templates       │
│     ├── System Prompt     - Agent's personality/role         │
│     ├── Tool Descriptions - How to use each tool             │
│     └── Output Format     - JSON, function calls             │
│                                                               │
│  5. Orchestration Loop     - Main agent loop                 │
│     ├── Parse Input       - Understand user request          │
│     ├── Decide Action     - Choose tool or respond           │
│     ├── Execute Tool      - Run the selected tool            │
│     ├── Process Result    - Analyze tool output              │
│     └── Iterate/Respond   - Continue or return answer        │
│                                                               │
└──────────────────────────────────────────────────────────────┘
```

---

## Step-by-Step Guide

### Step 1: Set Up Your Environment

```bash
# Create project directory
mkdir -p ~/surya/AI/my-agent
cd ~/surya/AI/my-agent

# Create virtual environment (recommended)
python3 -m venv venv
source venv/bin/activate

# Install dependencies
pip install requests pydantic rich
```

### Step 2: Define Your Tools

Tools are functions that the agent can call. Each tool needs:
- **Name**: Unique identifier
- **Description**: What the tool does (for the LLM to understand)
- **Parameters**: Input schema
- **Function**: The actual implementation

```python
# Example tool definition
tools = [
    {
        "name": "read_file",
        "description": "Read the contents of a file",
        "parameters": {
            "type": "object",
            "properties": {
                "path": {"type": "string", "description": "Path to the file"}
            },
            "required": ["path"]
        }
    }
]
```

### Step 3: Create the System Prompt

The system prompt defines the agent's behavior:

```python
SYSTEM_PROMPT = """
You are an AI assistant with access to tools.

Available tools:
{tool_descriptions}

To use a tool, respond with:
```tool
{"tool": "tool_name", "params": {"key": "value"}}
```

Guidelines:
- Think step by step
- Use tools when needed
- Be concise and helpful
"""
```

### Step 4: Build the Agent Loop

The core loop that makes an agent work:

```python
def agent_loop(user_input):
    messages = [system_prompt, user_input]

    while True:
        # 1. Get LLM response
        response = call_llm(messages)

        # 2. Check for tool calls
        tool_calls = extract_tool_calls(response)

        if not tool_calls:
            # No tools needed, return response
            return response

        # 3. Execute tools
        for tool_call in tool_calls:
            result = execute_tool(tool_call)
            messages.append({"role": "tool", "content": result})

        # 4. Continue loop with tool results
        # The LLM will process results and decide next action
```

### Step 5: Connect to Ollama

```python
import requests

def call_ollama(prompt, model="chitti:latest"):
    response = requests.post(
        "http://localhost:11434/api/generate",
        json={
            "model": model,
            "prompt": prompt,
            "stream": False
        }
    )
    return response.json()["response"]
```

---

## Frameworks & Tools

### Option 1: Build from Scratch (Like Chitti Code)
- Full control
- No dependencies
- Learn everything
- More work

### Option 2: LangChain
```python
from langchain_community.llms import Ollama
from langchain.agents import initialize_agent, Tool

llm = Ollama(model="chitti")
tools = [Tool(name="...", func=..., description="...")]
agent = initialize_agent(tools, llm, agent="zero-shot-react-description")
```

### Option 3: LangGraph (Stateful Agents)
```python
from langgraph.graph import StateGraph
# Build complex agent workflows with state management
```

### Option 4: CrewAI (Multi-Agent)
```python
from crewai import Agent, Task, Crew

researcher = Agent(role="Researcher", goal="...", llm=ollama)
writer = Agent(role="Writer", goal="...", llm=ollama)
crew = Crew(agents=[researcher, writer], tasks=[...])
```

### Option 5: Autogen (Microsoft)
```python
from autogen import AssistantAgent, UserProxyAgent
# Conversational multi-agent systems
```

---

## Examples

See the example files in this directory:
- `simple_agent.py` - Basic agent from scratch
- `langchain_agent.py` - Using LangChain
- `multi_agent.py` - Multiple agents working together

---

## Best Practices

1. **Start Simple** - Build a basic agent first, then add features
2. **Clear Tool Descriptions** - LLM needs to understand what each tool does
3. **Error Handling** - Tools can fail; handle errors gracefully
4. **Token Management** - Large contexts cost more; summarize when needed
5. **Safety** - Validate inputs, limit dangerous operations
6. **Logging** - Log everything for debugging
7. **Testing** - Test each tool individually before integrating

---

## Next Steps

1. Run the example agents
2. Add custom tools for your use case
3. Experiment with different models
4. Add memory/persistence
5. Build multi-agent systems

