#!/usr/bin/env python3
"""
AI Agent using LangChain + Ollama
A more structured approach with a popular framework
"""

import os
import subprocess
from typing import Optional

# Check if langchain is installed
try:
    from langchain_community.llms import Ollama
    from langchain.agents import AgentExecutor, create_react_agent
    from langchain.tools import Tool, StructuredTool
    from langchain.prompts import PromptTemplate
    from langchain.memory import ConversationBufferMemory
    from pydantic import BaseModel, Field
except ImportError:
    print("Installing required packages...")
    os.system("pip3 install langchain langchain-community")
    from langchain_community.llms import Ollama
    from langchain.agents import AgentExecutor, create_react_agent
    from langchain.tools import Tool, StructuredTool
    from langchain.prompts import PromptTemplate
    from langchain.memory import ConversationBufferMemory
    from pydantic import BaseModel, Field


# ============== CONFIGURATION ==============

MODEL = "chitti:latest"
OLLAMA_URL = "http://localhost:11434"


# ============== TOOL DEFINITIONS ==============

class FileReadInput(BaseModel):
    """Input for reading a file"""
    path: str = Field(description="Path to the file to read")


class FileWriteInput(BaseModel):
    """Input for writing a file"""
    path: str = Field(description="Path to the file")
    content: str = Field(description="Content to write")


class CommandInput(BaseModel):
    """Input for running a command"""
    command: str = Field(description="Shell command to execute")


class SearchInput(BaseModel):
    """Input for searching files"""
    query: str = Field(description="Text to search for")
    directory: str = Field(default=".", description="Directory to search in")


def read_file(path: str) -> str:
    """Read a file's contents"""
    try:
        with open(path, 'r', encoding='utf-8') as f:
            content = f.read()
            if len(content) > 3000:
                return content[:3000] + "\n... (truncated)"
            return content
    except FileNotFoundError:
        return f"Error: File not found: {path}"
    except Exception as e:
        return f"Error: {str(e)}"


def write_file(path: str, content: str) -> str:
    """Write content to a file"""
    try:
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(content)
        return f"Successfully wrote {len(content)} bytes to {path}"
    except Exception as e:
        return f"Error: {str(e)}"


def run_command(command: str) -> str:
    """Run a shell command"""
    try:
        result = subprocess.run(
            command,
            shell=True,
            capture_output=True,
            text=True,
            timeout=30,
            cwd=os.getcwd()
        )
        output = result.stdout
        if result.stderr:
            output += f"\nSTDERR: {result.stderr}"
        if result.returncode != 0:
            output += f"\nExit code: {result.returncode}"
        return output.strip() or "(no output)"
    except subprocess.TimeoutExpired:
        return "Error: Command timed out after 30 seconds"
    except Exception as e:
        return f"Error: {str(e)}"


def search_in_files(query: str, directory: str = ".") -> str:
    """Search for text in files"""
    try:
        result = subprocess.run(
            f"grep -r -n -i '{query}' {directory} 2>/dev/null | head -20",
            shell=True,
            capture_output=True,
            text=True,
            timeout=10
        )
        return result.stdout.strip() or "No matches found"
    except Exception as e:
        return f"Error: {str(e)}"


def list_directory(path: str = ".") -> str:
    """List directory contents"""
    try:
        items = os.listdir(path)
        result = []
        for item in sorted(items)[:50]:
            full_path = os.path.join(path, item)
            if os.path.isdir(full_path):
                result.append(f"📁 {item}/")
            else:
                size = os.path.getsize(full_path)
                result.append(f"📄 {item} ({size} bytes)")
        return "\n".join(result) if result else "(empty)"
    except Exception as e:
        return f"Error: {str(e)}"


def get_current_directory() -> str:
    """Get current working directory"""
    return os.getcwd()


# Create LangChain tools
tools = [
    StructuredTool.from_function(
        func=read_file,
        name="read_file",
        description="Read the contents of a file. Input: file path.",
        args_schema=FileReadInput
    ),
    StructuredTool.from_function(
        func=lambda path, content: write_file(path, content),
        name="write_file",
        description="Write content to a file (creates or overwrites). Input: path and content.",
        args_schema=FileWriteInput
    ),
    StructuredTool.from_function(
        func=run_command,
        name="run_command",
        description="Execute a shell/bash command. Input: the command to run.",
        args_schema=CommandInput
    ),
    Tool(
        name="list_directory",
        func=list_directory,
        description="List files and folders in a directory. Input: directory path (optional, defaults to current)."
    ),
    Tool(
        name="search_files",
        func=lambda q: search_in_files(q),
        description="Search for text in files (like grep). Input: search query."
    ),
    Tool(
        name="current_directory",
        func=lambda _: get_current_directory(),
        description="Get the current working directory. No input needed."
    ),
]


# ============== AGENT SETUP ==============

# ReAct-style prompt template
REACT_PROMPT = """You are a helpful AI coding assistant. You have access to the following tools:

{tools}

Use the following format:

Question: the input question you must answer
Thought: you should always think about what to do
Action: the action to take, should be one of [{tool_names}]
Action Input: the input to the action
Observation: the result of the action
... (this Thought/Action/Action Input/Observation can repeat N times)
Thought: I now know the final answer
Final Answer: the final answer to the original input question

Begin!

Question: {input}
Thought: {agent_scratchpad}"""


def create_agent(model: str = MODEL):
    """Create and return a LangChain agent"""

    # Initialize Ollama LLM
    llm = Ollama(
        model=model,
        base_url=OLLAMA_URL,
        temperature=0.7,
    )

    # Create the prompt
    prompt = PromptTemplate.from_template(REACT_PROMPT)

    # Create the agent
    agent = create_react_agent(llm, tools, prompt)

    # Create memory
    memory = ConversationBufferMemory(memory_key="chat_history", return_messages=True)

    # Create the executor
    agent_executor = AgentExecutor(
        agent=agent,
        tools=tools,
        memory=memory,
        verbose=True,  # Show reasoning process
        handle_parsing_errors=True,
        max_iterations=10,
    )

    return agent_executor


# ============== MAIN ==============

def main():
    import argparse
    parser = argparse.ArgumentParser(description="LangChain AI Agent")
    parser.add_argument("--model", "-m", default=MODEL, help="Ollama model")
    parser.add_argument("--query", "-q", help="Single query (non-interactive)")
    args = parser.parse_args()

    print("=" * 50)
    print("LangChain AI Agent")
    print(f"Model: {args.model}")
    print("Type 'exit' to quit")
    print("=" * 50)

    agent = create_agent(args.model)

    if args.query:
        result = agent.invoke({"input": args.query})
        print(f"\nResult: {result['output']}")
        return

    # Interactive mode
    while True:
        try:
            user_input = input("\n👤 You: ").strip()

            if not user_input:
                continue
            if user_input.lower() == 'exit':
                print("Goodbye!")
                break

            result = agent.invoke({"input": user_input})
            print(f"\n🤖 Agent: {result['output']}")

        except KeyboardInterrupt:
            print("\nUse 'exit' to quit")
        except Exception as e:
            print(f"Error: {e}")


if __name__ == "__main__":
    main()
