"""InvestGuard backend: FastAPI + SSE in front of the ADK crew.

Endpoints (architecture section 4):
  POST /api/check            {input_text} or {url} -> {session_id}
  GET  /api/stream/{id}      SSE trace events, final event = full payload
  POST /api/approve          record human approval/rejection of a draft
  GET  /api/health           liveness for Render
  GET  /api/test-set         labelled test set for the eval display

Session-only: nothing pasted is stored beyond the in-memory session.
GOOGLE_API_KEY comes from the environment (Render dashboard), never
the repo. CORS origins come from CORS_ORIGINS (comma-separated);
*.vercel.app is always allowed for the frontend preview deploys.
"""
import asyncio
import ipaddress
import json
import os
import socket
import uuid
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from crew.agents import MODEL
from crew.runner import run_check

app = FastAPI(title="InvestGuard API", version="1.0.0")

_origins = [o.strip() for o in os.getenv(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173,"
    "http://localhost:4173,http://127.0.0.1:4173").split(",")
    if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_origins,
    allow_origin_regex=r"https://[a-z0-9-]+\.vercel\.app",
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

# session_id -> {events: [], queue: asyncio.Queue, result, approvals: {}}
SESSIONS = {}
MAX_INPUT_CHARS = 20000


class CheckRequest(BaseModel):
    input_text: str | None = None
    url: str | None = None


class ApproveRequest(BaseModel):
    session_id: str
    draft_id: str  # verification_request | regulator_report
    decision: str  # approved | rejected


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self._skip = [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "noscript"):
            self._skip += 1

    def handle_endtag(self, tag):
        if tag in ("script", "style", "noscript") and self._skip:
            self._skip -= 1

    def handle_data(self, data):
        if not self._skip and data.strip():
            self.parts.append(data.strip())


async def _fetch_url_text(url):
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise HTTPException(400, "URL must be a public http(s) address.")
    try:
        infos = await asyncio.to_thread(
            socket.getaddrinfo, parsed.hostname, None)
        for info in infos:
            ip = ipaddress.ip_address(info[4][0])
            if ip.is_private or ip.is_loopback or ip.is_link_local:
                raise HTTPException(400, "URL must be a public address.")
    except socket.gaierror:
        raise HTTPException(400, "That host could not be resolved.")
    async with httpx.AsyncClient(timeout=10, follow_redirects=True) as client:
        resp = await client.get(url, headers={"User-Agent": "InvestGuard/1.0"})
        resp.raise_for_status()
    parser = _TextExtractor()
    parser.feed(resp.text[:500_000])
    return "\n".join(parser.parts)[:MAX_INPUT_CHARS]


async def _run_session(session_id, raw_input):
    store = SESSIONS[session_id]

    async def emit(event):
        store["events"].append(event)
        await store["queue"].put(event)

    try:
        store["result"] = await run_check(raw_input, emit)
    except Exception as exc:  # run_check handles its own errors; last resort
        store["result"] = {"status": "error", "error": str(exc)[:300],
                           "verdict": None, "flags": [], "unchecked": [],
                           "extracted": None, "drafts": None,
                           "verifier_report": None,
                           "trace": store["events"]}
    await store["queue"].put(None)  # stream sentinel


@app.get("/")
async def root():
    return {"service": "InvestGuard API", "model": MODEL,
            "endpoints": ["/api/check", "/api/stream/{session_id}",
                          "/api/approve", "/api/health", "/api/test-set"]}


@app.get("/api/health")
async def health():
    return {"status": "ok", "model": MODEL,
            "api_key_configured": bool(os.getenv("GOOGLE_API_KEY")),
            "tavily_configured": bool(os.getenv("TAVILY_API_KEY")),
            "safe_browsing_configured": bool(
                os.getenv("SAFE_BROWSING_API_KEY")
                or os.getenv("GOOGLE_API_KEY"))}


@app.post("/api/check")
async def check(req: CheckRequest):
    if req.url:
        try:
            raw_input = await _fetch_url_text(req.url)
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(502, f"Could not fetch that page ({type(exc).__name__}).")
        if not raw_input.strip():
            raise HTTPException(422, "No readable text found at that URL.")
    elif req.input_text and req.input_text.strip():
        raw_input = req.input_text.strip()[:MAX_INPUT_CHARS]
    else:
        raise HTTPException(400, "Send input_text or url.")
    if not os.getenv("GOOGLE_API_KEY"):
        raise HTTPException(503, "Server is missing GOOGLE_API_KEY.")
    session_id = uuid.uuid4().hex
    SESSIONS[session_id] = {"events": [], "queue": asyncio.Queue(),
                            "result": None, "approvals": {}}
    asyncio.create_task(_run_session(session_id, raw_input))
    return {"session_id": session_id}


@app.get("/api/stream/{session_id}")
async def stream(session_id: str, request: Request):
    store = SESSIONS.get(session_id)
    if store is None:
        raise HTTPException(404, "Unknown session.")

    async def events():
        sent = 0
        while True:
            while sent < len(store["events"]):
                yield f"data: {json.dumps(store['events'][sent])}\n\n"
                sent += 1
            if store["result"] is not None:
                yield f"data: {json.dumps({'type': 'payload', **store['result']})}\n\n"
                return
            try:
                await asyncio.wait_for(store["queue"].get(), timeout=15)
            except asyncio.TimeoutError:
                yield ": heartbeat\n\n"
            if await request.is_disconnected():
                return

    return StreamingResponse(events(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache",
                                      "X-Accel-Buffering": "no"})


@app.post("/api/approve")
async def approve(req: ApproveRequest):
    store = SESSIONS.get(req.session_id)
    if store is None:
        raise HTTPException(404, "Unknown session.")
    if req.draft_id not in ("verification_request", "regulator_report"):
        raise HTTPException(400, "Unknown draft_id.")
    if req.decision not in ("approved", "rejected"):
        raise HTTPException(400, "Decision must be approved or rejected.")
    # Approval is recorded only. Nothing is ever sent by the system.
    store["approvals"][req.draft_id] = req.decision
    return {"ok": True, "approvals": store["approvals"]}


@app.get("/api/test-set")
async def test_set():
    path = Path(__file__).parent / "data" / "test_set.json"
    if not path.exists():
        return {"cases": [], "note": "Labelled test set not added yet."}
    return json.loads(path.read_text(encoding="utf-8"))
