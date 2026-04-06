import os
import json
import httpx
import asyncio
import tempfile
import traceback
from pathlib import Path
from typing import Optional, AsyncGenerator

from fastapi import FastAPI, UploadFile, File, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, StreamingResponse
from pydantic import BaseModel

# ── optional deps ────────────────────────────────────────────────────────────
try:
    import pdfplumber
    PDF_OK = True
except ImportError:
    PDF_OK = False

try:
    import whisper
    _whisper_model = None
    WHISPER_OK = True
except ImportError:
    WHISPER_OK = False

try:
    from duckduckgo_search import DDGS
    DDG_OK = True
except ImportError:
    DDG_OK = False

# ── config ───────────────────────────────────────────────────────────────────
OLLAMA_BASE   = os.getenv("OLLAMA_BASE", "http://localhost:11434")
OLLAMA_MODEL  = os.getenv("OLLAMA_MODEL", "llama3.2")
UPLOAD_DIR    = Path(__file__).parent / "uploads"
UPLOAD_DIR.mkdir(exist_ok=True)

app = FastAPI(title="Local AI Assistant")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Serve frontend
FRONTEND = Path(__file__).parent.parent / "frontend"
if FRONTEND.exists():
    app.mount("/static", StaticFiles(directory=str(FRONTEND)), name="static")

# ── helpers ──────────────────────────────────────────────────────────────────

def get_whisper():
    global _whisper_model
    if _whisper_model is None:
        _whisper_model = whisper.load_model("base")
    return _whisper_model


async def ollama_stream(prompt: str, system: str = "") -> AsyncGenerator[str, None]:
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": True,
    }
    if system:
        payload["system"] = system

    try:
        async with httpx.AsyncClient(timeout=120) as client:
            async with client.stream("POST", f"{OLLAMA_BASE}/api/generate", json=payload) as resp:
                if resp.status_code != 200:
                    yield f"[Ollama error {resp.status_code}]"
                    return
                async for line in resp.aiter_lines():
                    if line:
                        try:
                            data = json.loads(line)
                            token = data.get("response", "")
                            if token:
                                yield token
                            if data.get("done"):
                                break
                        except json.JSONDecodeError:
                            pass
    except httpx.ConnectError:
        yield "\n\n⚠️ Cannot connect to Ollama. Make sure it's running: `ollama serve`"
    except Exception as e:
        yield f"\n\n⚠️ Error: {e}"


async def ollama_complete(prompt: str, system: str = "") -> str:
    result = []
    async for token in ollama_stream(prompt, system):
        result.append(token)
    return "".join(result)


def ddg_search(query: str, max_results: int = 5) -> list[dict]:
    if not DDG_OK:
        return [{"title": "duckduckgo-search not installed", "body": "", "href": ""}]
    try:
        with DDGS() as ddgs:
            return list(ddgs.text(query, max_results=max_results))
    except Exception as e:
        return [{"title": f"Search error: {e}", "body": "", "href": ""}]


def format_search_results(results: list[dict]) -> str:
    if not results:
        return "No results found."
    lines = []
    for i, r in enumerate(results, 1):
        lines.append(f"[{i}] {r.get('title','')}\n{r.get('body','')}\nURL: {r.get('href','')}")
    return "\n\n".join(lines)


# ── models ───────────────────────────────────────────────────────────────────

class ChatRequest(BaseModel):
    message: str
    history: list[dict] = []
    web_search: bool = False
    stream: bool = True


class SearchRequest(BaseModel):
    query: str
    max_results: int = 5


# ── routes ───────────────────────────────────────────────────────────────────

@app.get("/")
async def index():
    fp = FRONTEND / "index.html"
    if fp.exists():
        return FileResponse(str(fp))
    return {"status": "AI Assistant API running", "docs": "/docs"}


@app.get("/api/status")
async def status():
    """Check which capabilities are available."""
    ollama_ok = False
    models = []
    try:
        async with httpx.AsyncClient(timeout=5) as c:
            r = await c.get(f"{OLLAMA_BASE}/api/tags")
            if r.status_code == 200:
                ollama_ok = True
                models = [m["name"] for m in r.json().get("models", [])]
    except Exception:
        pass

    return {
        "ollama": ollama_ok,
        "current_model": OLLAMA_MODEL,
        "available_models": models,
        "web_search": DDG_OK,
        "pdf": PDF_OK,
        "whisper": WHISPER_OK,
    }


@app.get("/api/models")
async def list_models():
    try:
        async with httpx.AsyncClient(timeout=5) as c:
            r = await c.get(f"{OLLAMA_BASE}/api/tags")
            if r.status_code == 200:
                return r.json()
    except Exception as e:
        raise HTTPException(500, f"Cannot reach Ollama: {e}")


@app.post("/api/chat/stream")
async def chat_stream(req: ChatRequest):
    """SSE streaming chat endpoint."""
    search_context = ""
    search_results_raw = []

    if req.web_search:
        search_results_raw = ddg_search(req.message)
        search_context = format_search_results(search_results_raw)

    # Build prompt with history
    history_text = ""
    for turn in req.history[-10:]:
        role = turn.get("role", "user")
        content = turn.get("content", "")
        history_text += f"\n{role.upper()}: {content}"

    system = (
        "You are a helpful, concise AI assistant. "
        "Answer questions accurately. Use markdown for formatting when helpful."
    )

    if search_context:
        prompt = (
            f"{history_text}\n\nUSER: {req.message}\n\n"
            f"Web search results for context:\n{search_context}\n\n"
            "Using the search results above, answer the user's question. "
            "Cite sources where relevant (e.g. [1], [2]).\nASSISTANT:"
        )
    else:
        prompt = f"{history_text}\n\nUSER: {req.message}\nASSISTANT:"

    async def event_generator():
        # First, send search results if any
        if search_results_raw:
            meta = json.dumps({"type": "search_results", "data": search_results_raw})
            yield f"data: {meta}\n\n"

        # Stream AI response
        async for token in ollama_stream(prompt, system):
            payload = json.dumps({"type": "token", "data": token})
            yield f"data: {payload}\n\n"

        yield f"data: {json.dumps({'type': 'done'})}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


@app.post("/api/search")
async def web_search_endpoint(req: SearchRequest):
    results = ddg_search(req.query, req.max_results)
    return {"results": results}


@app.post("/api/upload/pdf")
async def upload_pdf(file: UploadFile = File(...)):
    if not file.filename.lower().endswith(".pdf"):
        raise HTTPException(400, "Only PDF files are accepted")

    if not PDF_OK:
        raise HTTPException(500, "pdfplumber not installed. Run: pip install pdfplumber")

    # Save file
    dest = UPLOAD_DIR / file.filename
    content = await file.read()
    dest.write_bytes(content)

    # Extract text
    try:
        pages_text = []
        with pdfplumber.open(str(dest)) as pdf:
            for i, page in enumerate(pdf.pages):
                text = page.extract_text() or ""
                if text.strip():
                    pages_text.append(f"--- Page {i+1} ---\n{text}")
        full_text = "\n\n".join(pages_text)
    except Exception as e:
        raise HTTPException(500, f"PDF extraction failed: {e}")

    if not full_text.strip():
        return {"filename": file.filename, "pages": 0, "text": "", "summary": "No extractable text found in this PDF."}

    # Summarize with Ollama
    truncated = full_text[:6000]  # limit context
    summary_prompt = (
        f"Please provide a comprehensive summary of the following document. "
        f"Include key points, main topics, and important details.\n\n{truncated}"
    )
    summary = await ollama_complete(summary_prompt)

    return {
        "filename": file.filename,
        "pages": len(pages_text),
        "text": full_text[:3000] + ("..." if len(full_text) > 3000 else ""),
        "summary": summary,
        "char_count": len(full_text),
    }


@app.post("/api/upload/mp3")
async def upload_mp3(file: UploadFile = File(...)):
    if not file.filename.lower().endswith((".mp3", ".wav", ".m4a", ".ogg", ".flac")):
        raise HTTPException(400, "Audio files only (mp3, wav, m4a, ogg, flac)")

    if not WHISPER_OK:
        raise HTTPException(500, "openai-whisper not installed. Run: pip install openai-whisper")

    # Save file
    dest = UPLOAD_DIR / file.filename
    content = await file.read()
    dest.write_bytes(content)

    # Transcribe
    try:
        model = get_whisper()
        result = model.transcribe(str(dest))
        transcript = result["text"].strip()
        language = result.get("language", "unknown")
    except Exception as e:
        raise HTTPException(500, f"Transcription failed: {e}")

    if not transcript:
        return {"filename": file.filename, "transcript": "", "summary": "No speech detected.", "language": "unknown"}

    # Summarize transcript
    summary_prompt = (
        f"The following is a transcript from an audio file. "
        f"Please provide a clear summary of the key points discussed:\n\n{transcript[:5000]}"
    )
    summary = await ollama_complete(summary_prompt)

    return {
        "filename": file.filename,
        "language": language,
        "transcript": transcript,
        "word_count": len(transcript.split()),
        "summary": summary,
    }


@app.websocket("/ws/chat")
async def websocket_chat(ws: WebSocket):
    await ws.accept()
    try:
        while True:
            data = await ws.receive_json()
            message = data.get("message", "")
            use_search = data.get("web_search", False)

            if use_search:
                results = ddg_search(message)
                await ws.send_json({"type": "search_results", "data": results})
                ctx = format_search_results(results)
                prompt = f"USER: {message}\n\nWeb results:\n{ctx}\n\nASSISTANT:"
            else:
                prompt = f"USER: {message}\nASSISTANT:"

            async for token in ollama_stream(prompt):
                await ws.send_json({"type": "token", "data": token})

            await ws.send_json({"type": "done"})
    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await ws.send_json({"type": "error", "data": str(e)})
        except Exception:
            pass
