# InvestGuard frontend

Live: https://investguardai.vercel.app · Backend: https://investguard-api.onrender.com

React 19 + Vite + TypeScript + Tailwind CSS v4. Paste an investment
pitch, adviser message, or platform URL; the ADK crew
(`gemini-3.5-flash-lite`) streams its trace over SSE and the
deterministic rules engine (**R1–R9**) returns SAFE / CAUTION /
DO NOT INVEST with quoted evidence, evidence receipts (return-maths,
OFAC SDN screening, Wayback first capture, Google Safe Browsing), a
copyable verdict receipt with print-to-PDF, and regulator report
cards. Drafts are held for human approval; nothing is sent
automatically. If the AI crew is rate-limited, the degraded
deterministic verdict is shown with an honest note — never hidden,
never presented as the full check.

## Run locally

```
npm install
VITE_API_URL=http://localhost:8000 npm run dev
```

`npm run build` for production, `npm run lint` for Oxlint.
