#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────
#  ARIA — Local AI Assistant  |  Startup Script
# ─────────────────────────────────────────────────────────────
set -e

GREEN='\033[0;32m'; CYAN='\033[0;36m'; YELLOW='\033[1;33m'; RED='\033[0;31m'; NC='\033[0m'

echo -e "${CYAN}"
echo "  █████╗ ██████╗ ██╗ █████╗ "
echo " ██╔══██╗██╔══██╗██║██╔══██╗"
echo " ███████║██████╔╝██║███████║"
echo " ██╔══██║██╔══██╗██║██╔══██║"
echo " ██║  ██║██║  ██║██║██║  ██║"
echo " ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝╚═╝  ╚═╝"
echo -e "${NC}  Local AI Assistant — Startup"
echo "──────────────────────────────────────────"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND="$SCRIPT_DIR/backend"

# ── 1. Python check ──────────────────────────────────────────
echo -e "\n${CYAN}[1/4]${NC} Checking Python..."
if ! command -v python3 &>/dev/null; then
  echo -e "${RED}✗ Python 3 not found. Install it first.${NC}"; exit 1
fi
echo -e "${GREEN}✓ $(python3 --version)${NC}"

# ── 2. Install deps ──────────────────────────────────────────
echo -e "\n${CYAN}[2/4]${NC} Installing Python dependencies..."
pip3 install -q -r "$BACKEND/requirements.txt"
echo -e "${GREEN}✓ Dependencies installed${NC}"

# ── 3. Ollama check ──────────────────────────────────────────
echo -e "\n${CYAN}[3/4]${NC} Checking Ollama..."
if command -v ollama &>/dev/null; then
  # Try to start if not running
  if ! curl -s http://localhost:11434/api/tags &>/dev/null; then
    echo -e "${YELLOW}⚡ Starting Ollama in background...${NC}"
    ollama serve &>/tmp/ollama.log &
    sleep 2
  fi
  echo -e "${GREEN}✓ Ollama is running${NC}"

  # Check if llama3.2 is pulled
  MODEL="${OLLAMA_MODEL:-llama3.2}"
  if ! ollama list 2>/dev/null | grep -q "$MODEL"; then
    echo -e "${YELLOW}⚡ Pulling model: $MODEL (this may take a while)...${NC}"
    ollama pull "$MODEL"
  fi
  echo -e "${GREEN}✓ Model ready: $MODEL${NC}"
else
  echo -e "${YELLOW}⚠ Ollama not found. Install from: https://ollama.com/download${NC}"
  echo "  The app will still start but AI features won't work."
fi

# ── 4. Start backend ─────────────────────────────────────────
echo -e "\n${CYAN}[4/4]${NC} Starting FastAPI backend..."
echo ""
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo -e "${GREEN}  🚀 ARIA is starting!${NC}"
echo -e "${GREEN}  📡 API:      http://localhost:8000${NC}"
echo -e "${GREEN}  🌐 Web UI:   http://localhost:8000${NC}"
echo -e "${GREEN}  📖 API Docs: http://localhost:8000/docs${NC}"
echo -e "${GREEN}━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━${NC}"
echo ""

cd "$BACKEND"
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
