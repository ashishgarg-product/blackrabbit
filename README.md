# ARIA — Local AI Assistant

A full-stack local AI assistant with a beautiful dark web UI, powered by Ollama, with web search, PDF analysis, and audio transcription.

---

## 🚀 Quick Start

### Prerequisites

| Requirement | Install |
|---|---|
| Python 3.10+ | [python.org](https://python.org) |
| Ollama | [ollama.com/download](https://ollama.com/download) |

### 1. Install & Run

```bash
# Clone or copy this folder to your machine
cd ai-assistant

# Make the startup script executable
chmod +x run.sh

# Run everything (installs deps, starts Ollama, starts backend)
./run.sh
```

Then open your browser at: **http://localhost:8000**

---

### 2. Manual Setup (if run.sh doesn't work)

```bash
# Install Python dependencies
pip install -r backend/requirements.txt

# Pull an Ollama model (do this once)
ollama pull llama3.2

# Start Ollama (in a separate terminal)
ollama serve

# Start the backend
cd backend
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

---

## 🎛️ Features

### 💬 Chat
- Real-time **streaming** AI responses
- Conversation history preserved per session
- Markdown rendering with syntax highlighting
- Toggle **Web Search** mode to ground responses with live results

### 🔍 Web Search
- Standalone search panel using **DuckDuckGo** (no API key needed)
- Rich result cards with titles, snippets, and URLs

### 📄 PDF Analyser
- Drag & drop or click to upload PDF
- **pdfplumber** extracts text from all pages
- AI generates a comprehensive summary
- Preview of extracted raw text

### 🎵 Audio Transcription
- Supports MP3, WAV, M4A, OGG, FLAC
- **OpenAI Whisper** (runs locally, no API key) transcribes speech
- AI summarises the transcript
- Detected language shown

### ⚙️ Settings
- View all system status in real time
- Switch Ollama models (click any available model)
- System health indicators in sidebar

---

## 🏗️ Architecture

```
ai-assistant/
├── backend/
│   ├── main.py          ← FastAPI app (API, streaming, file processing)
│   ├── requirements.txt ← Python deps
│   └── uploads/         ← Temp storage for uploaded files
├── frontend/
│   └── index.html       ← Single-file web UI (served by FastAPI)
├── run.sh               ← One-command startup script
└── README.md
```

**Backend**: FastAPI + Uvicorn  
**AI**: Ollama (any local model — llama3.2, mistral, phi3, gemma, etc.)  
**Search**: DuckDuckGo Search (Python library, no key needed)  
**PDF**: pdfplumber  
**Audio**: OpenAI Whisper (base model, runs locally)  
**Frontend**: Vanilla HTML/CSS/JS — no build step needed

---

## 🔧 Configuration

| Environment Variable | Default | Description |
|---|---|---|
| `OLLAMA_BASE` | `http://localhost:11434` | Ollama server URL |
| `OLLAMA_MODEL` | `llama3.2` | Model to use for inference |

Example:
```bash
OLLAMA_MODEL=mistral ./run.sh
```

---

## 🔌 API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/status` | Capability status |
| GET | `/api/models` | List Ollama models |
| POST | `/api/chat/stream` | SSE streaming chat |
| POST | `/api/search` | Web search |
| POST | `/api/upload/pdf` | Upload & process PDF |
| POST | `/api/upload/mp3` | Upload & transcribe audio |
| GET | `/docs` | Swagger UI |

---

## 🤖 Supported Ollama Models

Any model available via `ollama pull` works. Recommended:

```bash
ollama pull llama3.2      # Default, good all-rounder (2GB)
ollama pull mistral       # Fast, great for coding (4GB)
ollama pull phi3          # Microsoft's small model (2GB)
ollama pull gemma2        # Google's model (5GB)
ollama pull deepseek-r1   # Reasoning model (4GB)
```

---

## ❓ Troubleshooting

**"Cannot connect to Ollama"** → Run `ollama serve` in a terminal  
**"pdfplumber not installed"** → Run `pip install pdfplumber`  
**"openai-whisper not installed"** → Run `pip install openai-whisper`  
**Whisper is slow on first run** → It downloads the base model (~140MB) once  
**Port 8000 in use** → Change with `uvicorn main:app --port 8080`
