# InvestGuard

**Is this investment real?** Paste the pitch before money moves.

A three-agent crew (Google ADK) extracts the claims, checks them against
live records — SEC EDGAR, domain age (RDAP), web search — and returns a
verdict with quoted evidence: **SAFE / CAUTION / DO NOT INVEST**.
Deterministic rules R1–R7 decide; the model only extracts and drafts.
Nothing is sent without human approval. InvestGuard never touches money.

- `backend/` — FastAPI + ADK crew (Extractor → Verifier → Drafter)
- `frontend/` — React + Vite + Tailwind, live agent trace over SSE

Built by Team StackMinds for LabLab Agent Stack 48.
