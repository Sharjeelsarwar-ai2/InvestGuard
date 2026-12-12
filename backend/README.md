# InvestGuard backend — ADK crew + FastAPI, wired Sat 12 Dec

Local only. Nothing pushed, nothing deployed (repo is Sharjeel's,
single-writer). Architecture: `../investguard-architecture.md`.

## What's here

- `crew/agents.py` — Extractor → Verifier → Drafter (Google ADK
  `SequentialAgent`, `gemini-3.5-flash-lite`). Extractor outputs strict
  JSON; Verifier calls the check tools then `run_rules`; Drafter writes
  the verification request + regulator report as JSON. Check tools
  store results in session state and `run_rules` reads state only, so
  the model never re-types values the verdict depends on.
- `crew/rules.py` — deterministic R1–R7 engine + verdict logic.
  Interface: `run_rules(extracted, checks)` →
  `{verdict, flags[{id, rule, name, quote, source, severity}], unchecked}`.
  Swap in Hasnain's `rules.py` untouched if his arrives; same interface.
- `crew/tools.py` — `check_edgar(name)`, `check_domain_age(domain)`,
  stdlib only. Failures return None = "could not check", never a guess.
  RDAP tries Verisign (`.com`/`.net`) then rdap.org with retries —
  single attempts intermittently die from datacenter egress.
- `crew/runner.py` — runs the crew, streams trace events, assembles
  the verdict payload. Reliability backbone: if the crew dies before
  `run_rules` (rate limit, timeout), the backend recomputes the
  verdict itself; if the Drafter never runs, template drafts citing
  the flags fill in. Payload carries `degraded: true` in that case.
- `main.py` — FastAPI: `POST /api/check` `{input_text|url}` →
  `{session_id}`; `GET /api/stream/{id}` SSE trace + final payload;
  `POST /api/approve` records draft approval (nothing is ever sent);
  `GET /api/health`; `GET /api/test-set` (serves `data/test_set.json`
  when Laraib's labelled set lands; honest empty payload until then).
  CORS from `CORS_ORIGINS` env + `*.vercel.app`.
- `render.yaml` — Render blueprint; assumes this folder is pushed as
  `backend/` in the repo. `GOOGLE_API_KEY` set in the Render
  dashboard, never in the repo.
- `tests/test_rules.py` — 4 rules tests. `tests/smoke_live.py` — one
  full live crew run through the API (`scam` | `legit` argument).

## Verified live 12 Dec (local, real Gemini + EDGAR + RDAP)

- Scam pitch (NovaYield): **DO_NOT_INVEST, 5 flags** (R1, R2, R4, R5,
  R7) with quoted evidence; domain age honestly "could not check"
  (domain not registered); both drafts written by the Drafter. 8.9s.
- Legit pitch (Vanguard): **SAFE, 0 flags**, nothing unchecked —
  EDGAR found, vanguard.com registered 1995-09-06. 7.1s.
- Full HTTP path: health → check → SSE trace → payload → approve.
- Quota failure path: with Google Search in the Verifier, the search
  sub-agent 429'd twice and killed the run; backbone still returned
  the verdict + template drafts (`degraded: true`).

## Web search: Google Search first, Tavily fallback

Priority order is Sharjeel's call (12 Dec): **Google Search
grounding first; Tavily only when Google is rate-limited.** The 429
is a free-tier quota window — when it refreshes, Google answers and
Tavily never fires.

Mechanism note: the grounding call is made directly through the
genai SDK inside the `search_web` function tool, not via ADK's
built-in `GoogleSearchTool`. Live-tested 12 Dec, that tool's
internal sub-agent 429'd twice while sibling model calls succeeded,
and its failure killed the whole crew run (no Verifier report, no
Drafter) — a fallback after it could never execute. Same Gemini
grounding, wrapped so a 429 falls through to Tavily
(`TAVILY_API_KEY` env) instead of ending the run. DuckDuckGo lite
serves a block page to datacenter IPs — not used.

Search is bonus evidence only: it runs after `run_rules` and never
changes the verdict. Verified 12 Dec: mock chain (Google ok →
Tavily untouched; Google 429 → Tavily answers; both fail → "could
not check"), plus a live run where Google 429'd, Tavily key was not
set yet, and the crew still completed cleanly — DO_NOT_INVEST,
5 flags, drafts written, not degraded. `/api/health` reports
`tavily_configured`.

## Run locally

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
GOOGLE_API_KEY=... .venv/bin/uvicorn main:app --port 8000
```

One check ≈ 4 Gemini calls (Extractor, Verifier ×2, Drafter).
Free tier is 15 req/min — use a dedicated InvestGuard key on Render,
not a key shared with another live site.
