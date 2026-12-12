# InvestGuard — Pre-Investment Offer Verifier

**Track:** Agent Stack 48 (Track 01 - Specialized AI Agents)
**Team:** StackMinds

## The Problem
Investment fraud is the #1 loss category in the FBI IC3 2025 report — **$8.65 billion lost** across 72,984 complaints. Scammers use social media, WhatsApp, and fake platforms to pressure victims into moving money. Lookup tools exist, but nobody runs them *for* the investor before the money moves. 

## The Solution
InvestGuard is an AI agent built on the Google Agent Development Kit (ADK). Paste an investment pitch, WhatsApp message, or platform URL. A three-agent crew checks if it's real and returns a verdict with quoted evidence: **SAFE / CAUTION / DO NOT INVEST**.

## How it Works (Agentic Workflow)
1. **Extractor (Gemini 3.5 Flash-Lite):** Pulls platform name, promised returns, payment methods, and claims from the pitch.
2. **Verifier (Deterministic Rules + Live Tools):** Runs a pure Python rules engine (R1–R7) and live checks (SEC EDGAR, RDAP domain age, Google Search). The verdict is decided by rules, never LLM judgement.
3. **Drafter (Gemini 3.5 Flash-Lite):** Writes a verification request to the platform and a regulator report (SEC/FCA). Both are held for human approval.

## Tech Stack
*   **Frontend:** React 19 + Vite + TypeScript + Tailwind CSS v4
*   **Backend:** FastAPI (Python) + Server-Sent Events (SSE) for live traces
*   **AI/Agents:** Google ADK (Python) + Gemini 3.5 Flash-Lite
*   **Live Checks:** SEC EDGAR API, RDAP (Domain Age), Google Search

## Governance & Safety
*   **The agent never touches money.** It never executes payments.
*   **Nothing is sent automatically.** Every draft requires human approval.
*   **No "scam" labels.** The agent advises with evidence (quoted lines) and never labels a company a scam.

## How to Run Locally
1. Clone the repo: `git clone https://github.com/Sharjeelsarwar-ai2/InvestGuard`
2. Backend: `cd backend && pip install -r requirements.txt && GOOGLE_API_KEY=... uvicorn main:app --port 8000`
3. Frontend: `cd frontend && npm install && npm run dev` (set `VITE_API_URL` to the backend URL)

## Team StackMinds
*   **Sharjeel Sarwar** (Leader) — ADK Crew, Backend, Frontend, Deployment
*   **Hasnain Ahmad** — Rules Engine R1–R7, 25-Case Test Set, Evaluation, QA
*   **Laraib Khan** — Demo Script, Pitches, Design Assets, Project Page Copy

---
*Built for LabLab Agent Stack 48. Session-only: nothing you paste is stored.*