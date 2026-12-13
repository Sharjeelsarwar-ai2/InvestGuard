<div align="center">

# 🛡️ InvestGuard
### Pre-Investment Offer Verifier — *Stop the transfer before it happens.*

**Agents gather evidence. Rules decide. Humans approve.**

[![Live App](https://img.shields.io/badge/Live_Demo-investguardai.vercel.app-0e7490?style=for-the-badge&logo=vercel&logoColor=white)](https://investguardai.vercel.app)
[![API Health](https://img.shields.io/badge/API-FastAPI_on_Render-16a34a?style=for-the-badge&logo=fastapi&logoColor=white)](https://investguard-api.onrender.com/api/health)
[![Framework](https://img.shields.io/badge/Agents-Google_ADK-4285F4?style=for-the-badge&logo=google&logoColor=white)](#system-architecture)
[![Model](https://img.shields.io/badge/Model-Gemini_3.5_Flash_Lite-8E75B2?style=for-the-badge&logo=googlegemini&logoColor=white)](#agentic-workflow)
[![Hackathon](https://img.shields.io/badge/LabLab-Agent_Stack_48_(Track_01)-111827?style=for-the-badge)](#team-stackminds)

[Live Demo](https://investguardai.vercel.app) · [Architecture](#system-architecture) · [Rules Engine (R1–R9)](#deterministic-rules-engine-r1r9) · [Live Verification Tools](#live-evidence-tools) · [Evaluation](#evaluation) · [Quick Start](#quick-start)

</div>

---

## Executive Summary

Investment fraud is the **#1 financial loss category** in the FBI IC3 2025 Annual Report — **$8.65 billion lost across 72,984 complaints** ($7.2B in crypto investment fraud alone). Verification registries exist (SEC EDGAR, RDAP, OFAC SDN, Google Safe Browsing), yet virtually no retail investor runs them *before* wiring funds.

**InvestGuard** closes that gap in under 30 seconds. Paste an investment pitch, a WhatsApp/Telegram message, or a platform URL. A three-agent **Google ADK** crew gathers real-time external evidence, evaluates the offer against a **pure Python deterministic rules engine**, and returns an auditable verdict — **`SAFE`**, **`CAUTION`**, or **`DO NOT INVEST`** — with exact quoted evidence and human-gated regulatory drafts.

> **Core Design Principle:** We never call a company a "scam." We surface verifiable evidence, cite the exact quoted line from the offer, and let deterministic rules—not LLM intuition—decide the verdict.

---

## System Architecture

InvestGuard streams every agent step and tool execution to the browser in real time over **Server-Sent Events (SSE)**, making the verification trace an auditable proof rather than a black-box score.

```mermaid
flowchart LR
    U[User Browser<br/>React 19 + Vite + Tailwind v4] -->|POST /api/check + SSE| API[FastAPI Backend<br/>Render]
    API --> SEQ[Google ADK SequentialAgent]

    subgraph CREW [3-Agent Verification Crew]
        direction TB
        E[1. Extractor<br/>gemini-3.5-flash-lite<br/>Strict JSON Schema] --> V[2. Verifier<br/>Deterministic Rules R1-R9<br/>+ Live Evidence Tools]
        V --> D[3. Drafter<br/>gemini-3.5-flash-lite<br/>Verification + Regulator Drafts]
    end

    SEQ --> CREW

    subgraph TOOLS [Live Verification Tools]
        direction LR
        T1[SEC EDGAR]
        T2[RDAP Domain Age]
        T3[OFAC SDN]
        T4[Google Safe Browsing]
        T5[Wayback Machine]
        T6[Google Search / Tavily]
    end

    V <--> TOOLS
    D -->|Verdict + Evidence + Drafts| GATE[Verdict Desk UI<br/>Human-in-the-Loop Gate<br/>Approve / Edit / Discard]
```

### Why a Multi-Agent Crew (and Not a Single Prompt)?
Each agent owns a strictly scoped responsibility and failure boundary:
1. **Extractor (`gemini-3.5-flash-lite`):** Converts unstructured pitches, WhatsApp messages, or fetched URL text into a strict JSON schema (`platform_name`, `promised_returns`, `payment_method`, `contact_channel`, `registration_claims`, `urgency_language`). Non-investment inputs short-circuit cleanly.
2. **Verifier (Pure Python Rules Engine + Live Tools):** Runs deterministic rules **R1–R9** alongside live external checks. **The LLM never overrides the verdict.** If an external API fails or times out, it is explicitly reported as `could not check`—never silently treated as a pass.
3. **Drafter (`gemini-3.5-flash-lite`):** Generates two actionable documents from the verified evidence—a **Verification Request** to the advisor/platform and a **Regulator Report Draft** (SEC / FBI IC3 / FTC / FCA)—both locked behind an explicit human approval gate.

---

## Deterministic Rules Engine (R1–R9)

Every flag fired by `rules.py` cites the **exact verbatim quote** from the user's input and maps to a deterministic severity tier.

| ID | Rule | Trigger Condition | Severity |
| :--- | :--- | :--- | :---: |
| **R1** | **Guaranteed / Fixed High Returns** | Claims of `"guaranteed"`, `"risk-free"`, or fixed daily/weekly yields (e.g., `3% daily`) | `HIGH` |
| **R2** | **No Verifiable Registration** | Platform or advisor absent from SEC EDGAR full-text filings | `MEDIUM` |
| **R3** | **Newborn Domain** | Domain age `< 90 days` via RDAP lookup | `MEDIUM` |
| **R4** | **Fake Paperwork Claims** | Claims an `"SEC registration certificate"` (the SEC issues none) or cites Form D as approval | `HIGH` |
| **R5** | **Crypto-Address Payment** | Demands transfer directly to a crypto wallet rather than a regulated account | `HIGH` |
| **R6** | **Disappearing Contact** | WhatsApp/Telegram-only communication with no corporate domain or physical address | `MEDIUM` |
| **R7** | **Urgency & Secrecy Pressure** | Countdown tactics, `"deposit now"`, `"limited slots"`, or `"do not tell anyone"` | `MEDIUM` |
| **R8** | **OFAC SDN Wallet Hit** | Extracted wallet address matches the official US Treasury OFAC SDN sanctions list | `HIGH` |
| **R9** | **Google Safe Browsing Hit** | Offer URL flagged as phishing/malware via Google Safe Browsing Lookup API | `HIGH` |

### Verdict Decision Matrix

| Verdict | Deterministic Condition | Behavior |
| :--- | :--- | :--- |
| **`DO NOT INVEST`** | Any `HIGH` severity rule (`R1`, `R4`, `R5`, `R8`, `R9`) **OR** `>= 3` total flags | Surfaces red banner, return-maths reality check, evidence ledger, and regulator drafts. |
| **`CAUTION`** | `1–2` medium/low flags **OR** thin/incomplete evidence | Defaults to caution whenever verification is inconclusive. **Thin evidence never returns `SAFE`.** |
| **`SAFE`** | `0` flags **AND** sufficient verifiable checks completed | Returns green banner with explicit caveat: *"Based on what could be checked. Not investment advice."* |

---

## Live Evidence Tools

All live checks run server-side and cannot be skipped by the model:

| Check | Data Source | What It Proves | Failure Behavior |
| :--- | :--- | :--- | :--- |
| **Return-Maths Reality Check** | Deterministic Python math | Compounds claimed rates (e.g., `3% daily` turns `$1,000` into **`$48.5M` in 1 year**) | Always runs locally |
| **Securities Filings** | SEC EDGAR Full-Text API | Verifies whether the fund/entity has real public filings | Reports `could not check` |
| **Domain Age** | RDAP Protocol | Flags newly spun-up domains (`< 90 days`) | Reports `could not check` |
| **Sanctions Screening (R8)** | US Treasury OFAC SDN Snapshot | Screens crypto wallet addresses against sanctioned entities (daily refresh) | Reports `could not check` |
| **Historical Presence** | Internet Archive (Wayback Machine) | Cross-checks first capture date against claimed years in business | Reports `could not check` |
| **Phishing / Malware (R9)** | Google Safe Browsing API | Flags known malicious URLs with required Google attribution | Reports `could not check` |
| **Web Reputation** | Google Search (Tavily fallback) | Surfaces regulator warnings, complaints, and independent reviews | Reports `could not check` |

---

## Governance, Safety & Fault Tolerance

- **Zero Financial Execution:** InvestGuard never touches money, wallets, or payment rails.
- **Human-in-the-Loop Gate:** Drafted verification requests and regulator reports require explicit `Approve / Edit / Discard` confirmation. Approval is recorded for auditability; nothing is auto-sent.
- **Graceful Degradation:** If the LLM tier hits a rate limit, the deterministic rules engine and live checks still execute and return a clearly labelled **degraded-mode deterministic verdict**.
- **Privacy by Design (Session-Only):** User-pasted pitches and URLs are processed in memory and never persisted to a database.
- **Actionable Outputs:** Every verdict includes a copyable receipt, print-to-PDF export, and direct reporting routes to **SEC**, **FBI IC3**, **FTC**, and **FCA**.

---

## Evaluation

Evaluated against an open, in-repo **25-case labelled test set** (`backend/data/test_set.json`, also served live at `GET /api/test-set`):

| Category | Cases | Composition | Measured Accuracy |
| :--- | :---: | :--- | :---: |
| **Scam Pitches** | `10` | Reconstructed from SEC 19 Nov 2026 filings & FTC patterns *(explicitly labelled as reconstructions)* | **10 / 10** |
| **Legitimate Offerings** | `10` | Real, publicly registered funds & platforms (e.g., Vanguard VFIAX) | **10 / 10** (`0` false positives) |
| **Borderline / Thin Evidence** | `5` | Incomplete or ambiguous pitches designed to test the `CAUTION` boundary | **5 / 5** |
| **Total** | **`25`** | **Labelled 25-case benchmark** | **25 / 25 (100%)** |

> *Transparency Note: Only measured outputs from the live system are reported—never synthetic confidence scores or estimates.*

---

## Tech Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 19, TypeScript, Vite, Tailwind CSS v4 (deployed on **Vercel**) |
| **Backend** | Python 3.11+, FastAPI, Uvicorn, Server-Sent Events (SSE), Pydantic (deployed on **Render**) |
| **Agent Orchestration** | Google Agent Development Kit (**Google ADK**), `gemini-3.5-flash-lite` |
| **External Verification** | SEC EDGAR, RDAP, US Treasury OFAC SDN, Wayback Machine, Google Safe Browsing, Google Search / Tavily |

---

## API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `POST` | `/api/check` | Accepts `{ "input_text": "..." }` or `{ "url": "..." }`; initializes an ADK session and returns `{ "session_id" }`. |
| `GET` | `/api/stream/{session_id}` | Streams real-time SSE events (`agent_started`, `tool_called`, `tool_result`, `verdict_ready`). |
| `POST` | `/api/approve` | Records human approval/rejection of a draft (`{ session_id, draft_id, decision }`). No external sending. |
| `GET` | `/api/test-set` | Returns the public 25-case labelled evaluation dataset. |
| `GET` | `/api/health` | Service liveness check. |

---

## Quick Start

### Prerequisites
- **Python 3.11+**
- **Node.js 20+**
- A Google AI Studio API Key (`GOOGLE_API_KEY`)

### 1. Clone the Repository
```bash
git clone [https://github.com/Sharjeelsarwar-ai2/InvestGuard.git](https://github.com/Sharjeelsarwar-ai2/InvestGuard.git)
cd InvestGuard
```

### 2. Start the Backend (FastAPI + Google ADK)
```bash
cd backend
pip install -r requirements.txt
export GOOGLE_API_KEY="your_google_api_key"
# Optional keys for extended live checks:
# export TAVILY_API_KEY="your_tavily_key"
# export SAFE_BROWSING_API_KEY="your_safe_browsing_key"

uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 3. Start the Frontend (React 19 + Vite)
```bash
cd frontend
npm install
export VITE_API_URL="http://localhost:8000"
npm run dev
```

<details>
<summary><strong>Repository Layout</strong></summary>

```text
InvestGuard/
├── backend/
│   ├── main.py              # FastAPI app, SSE endpoints, CORS
│   ├── crew/
│   │   ├── agents.py        # Extractor, Verifier, Drafter (Google ADK LlmAgents)
│   │   ├── rules.py         # Deterministic rules engine (R1–R9) + verdict logic
│   │   ├── tools.py         # EDGAR, RDAP, OFAC, Wayback, Safe Browsing, Search
│   │   └── runner.py        # SequentialAgent orchestration + SSE streaming
│   ├── data/
│   │   └── test_set.json    # 25-case labelled evaluation dataset
│   └── requirements.txt
└── frontend/
    └── src/
        ├── components/      # PasteBox, AgentTrace, VerdictCard, EvidenceFlag, DraftCard, EvalPanel
        └── lib/             # API client & TypeScript types
```

</details>

---

## Team StackMinds

| Member | Role & Ownership |
| :--- | :--- |
| **Sharjeel Sarwar** *(Team Lead)* | Google ADK Crew, FastAPI Backend, Frontend Integration, Deployment |
| **Hasnain Ahmad** | Deterministic Rules Engine (R1–R9), 25-Case Test Set, Evaluation, QA |
| **Laraib Khan** | Demo Script, Test Pitches, Design Assets, Project Page Copy |

---

<div align="center">
  <sub>Built in 48 hours for <strong>LabLab Agent Stack 48 (Track 01: Specialized AI Agents)</strong> · December 2026</sub>
</div>
