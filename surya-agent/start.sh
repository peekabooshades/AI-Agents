#!/bin/bash
# Surya AI - Start Script

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo ""
echo "  ╔═══════════════════════════════════════════════╗"
echo "  ║         SURYA AI - Personal Agent             ║"
echo "  ╚═══════════════════════════════════════════════╝"
echo ""

# Check if Ollama is running
if ! curl -s http://localhost:11434/api/tags > /dev/null 2>&1; then
    echo "  ⚠️  Starting Ollama..."
    ollama serve &>/dev/null &
    sleep 3
fi

# Check for Flask
python3 -c "import flask" 2>/dev/null || {
    echo "  📦 Installing Flask..."
    pip3 install flask flask-cors -q
}

# Start the server
echo "  🚀 Starting Surya AI..."
echo "  📍 Open: http://localhost:5000"
echo ""

cd "$SCRIPT_DIR"
python3 server.py "$@"
