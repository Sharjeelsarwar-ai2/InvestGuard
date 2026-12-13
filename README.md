# InvestGuard — Pre-Investment Offer Verifier

**Live:** https://investguardai.vercel.app · **Backend:** https://investguard-api.onrender.com
**Track:** Agent Stack 48 (Track 01 - Specialized AI Agents)
**Team:** StackMinds

## The Problem
Investment fraud is the #1 loss category in the FBI IC3 2025 report — **$8.65 billion lost** across 72,984 complaints. Scammers use social media, WhatsApp, and fake platforms to pressure victims into moving money. Lookup tools exist, but nobody runs them *for* the investor before the money moves.

## The Solution
InvestGuard is an AI agent built on the Google Agent Development Kit (ADK). Paste an investment pitch, WhatsApp message, or platform URL. A three-agent crew checks if it's real and returns a verdict with quoted evidence: **SAFE / CAUTION / DO NOT INVEST**.

## How it Works (Agentic Workflow)
1. **Extractor (`gemini-3.5-flash-lite`):** Pulls platform name, promised returns, payment methods, and claims from the pitch.
2. **Verifier (Deterministic Rules + Live Tools):** Runs a pure Python rules engine (**R1–R9**) and live checks (SEC EDGAR, RDAP domain age, Google Search with Tavily fallback). The verdict is decided by rules, never LLM judgement.
3. **Drafter (`gemini-3.5-flash-lite`):** Writes a verification request to the platform and a regulator report. Both are held for human approval — nothing is ever sent automatically.

## Evidence checks (deterministic, cannot be skipped by the model)
- **Return-maths reality check** — compounds the pitch's own claimed rate ("3% daily → $1,000 becomes $48.5 million in one year").
- **OFAC SDN wallet screening (R8)** — wallet addresses in the pitch screened against the official US Treasury sanctions list (dated snapshot, refreshed daily).
- **Wayback first capture** — Internet Archive first-seen date vs claimed years in business.
- **Google Safe Browsing (R9)** — official Lookup API; a hit flags with Google's required attribution.
- **Verdict receipt + regulator routing** — copyable receipt, print-to-PDF, and SEC / FBI IC3 / FTC / FCA report cards with a copyable report summary.

Failed checks are reported as **"could not check"** — never folded into a pass. Thin evidence never returns SAFE. If the AI crew is rate-limited, the deterministic checks still produce a verdict, clearly labelled degraded.

## Tech Stack
*   **Frontend:** React 19 + Vite + TypeScript + Tailwind CSS v4 (Vercel)
*   **Backend:** FastAPI (Python) + Server-Sent Events (SSE) for live traces (Render)
*   **AI/Agents:** Google ADK (Python) + `gemini-3.5-flash-lite`
*   **Live Checks:** SEC EDGAR, RDAP, Google Search / Tavily, OFAC SDN, Wayback Machine, Google Safe Browsing

## Governance & Safety
*   **The agent never touches money.** It never executes payments.
*   **Nothing is sent automatically.** Every draft requires human approval.
*   **No "scam" labels.** The agent advises with evidence (quoted lines) and never labels a company a scam.
*   **Session-only:** nothing you paste is stored.

## Evaluation
Measured against a 25-case labelled test set (10 scam / 10 legitimate / 5 borderline), served live at `/api/test-set`. A fresh measured run against the live backend is in progress; only measured numbers are quoted, never estimates.

## How to Run Locally
1. Clone the repo: `git clone https://github.com/Sharjeelsarwar-ai2/InvestGuard`
2. Backend: `cd backend && pip install -r requirements.txt && GOOGLE_API_KEY=... uvicorn main:app --port 8000` (optional: `TAVILY_API_KEY`, `SAFE_BROWSING_API_KEY`)
3. Frontend: `cd frontend && npm install && npm run dev` (set `VITE_API_URL` to the backend URL)

## Team StackMinds
*   **Sharjeel Sarwar** (Leader) — ADK Crew, Backend, Frontend, Deployment
*   **Hasnain Ahmad** — Rules Engine, 25-Case Test Set, Evaluation, QA
*   **Laraib Khan** — Demo Script, Pitches, Design Assets, Project Page Copy

---
*Built for LabLab Agent Stack 48.*
