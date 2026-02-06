#!/bin/bash
# Setup script for AI Agent Development Environment

echo "=============================================="
echo "  AI Agent Development Environment Setup"
echo "=============================================="

# Check Python
echo -e "\n📦 Checking Python..."
if command -v python3 &> /dev/null; then
    PYTHON_VERSION=$(python3 --version)
    echo "   ✅ $PYTHON_VERSION"
else
    echo "   ❌ Python 3 not found. Please install Python 3.10+"
    exit 1
fi

# Check Ollama
echo -e "\n📦 Checking Ollama..."
if command -v ollama &> /dev/null; then
    echo "   ✅ Ollama installed"
    ollama list 2>/dev/null | head -5
else
    echo "   ❌ Ollama not found. Install from: https://ollama.ai"
fi

# Install Python packages
echo -e "\n📦 Installing Python packages..."

# Core packages
echo "   Installing core packages..."
pip3 install --quiet requests pydantic rich

# LangChain (optional but recommended)
echo "   Installing LangChain..."
pip3 install --quiet langchain langchain-community 2>/dev/null || echo "   ⚠️ LangChain install failed (optional)"

# Additional useful packages
echo "   Installing additional packages..."
pip3 install --quiet python-dotenv 2>/dev/null || true

echo -e "\n=============================================="
echo "  Setup Complete!"
echo "=============================================="
echo ""
echo "Available examples:"
echo "  1. python3 simple_agent.py      - Basic agent from scratch"
echo "  2. python3 langchain_agent.py   - LangChain-based agent"
echo "  3. python3 multi_agent.py       - Multi-agent system"
echo ""
echo "Make sure Ollama is running: ollama serve"
echo ""
