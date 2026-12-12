"""Live smoke test: one full crew run through the real API + SSE stream.

Needs GOOGLE_API_KEY in the environment. Usage:
  GOOGLE_API_KEY=... .venv/bin/python tests/smoke_live.py [scam|legit]
"""
import json
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from fastapi.testclient import TestClient  # noqa: E402
import main  # noqa: E402

PITCHES = {
    "scam": (
        "Assalam o alaikum brother, I am Ahmed from NovaYield Capital. "
        "Our VIP crypto platform gives guaranteed 3% daily returns, "
        "completely risk-free. We are fully registered - I can send you "
        "our SEC registration certificate as proof. Just deposit USDT to "
        "our wallet address and profits start tomorrow. Slots are limited, "
        "deposit now to lock your place. Details at novayield-vip.com - "
        "message me here on WhatsApp only, do not tell anyone about this "
        "opportunity."
    ),
    "legit": (
        "The Vanguard Total Stock Market Index Fund seeks to track the "
        "performance of a benchmark index that measures the investment "
        "return of the overall stock market. The fund invests in stocks "
        "across all market capitalisations. Past performance is not a "
        "guarantee of future results; investing involves risk, including "
        "possible loss of principal. The prospectus, available at "
        "vanguard.com, contains investment objectives, risks, charges "
        "and expenses. Vanguard, 100 Vanguard Boulevard, Malvern, PA."
    ),
}


def main_run():
    kind = sys.argv[1] if len(sys.argv) > 1 else "scam"
    client = TestClient(main.app)
    print("health:", client.get("/api/health").json())
    resp = client.post("/api/check", json={"input_text": PITCHES[kind]})
    print("check:", resp.status_code, resp.json())
    session_id = resp.json()["session_id"]
    payload = None
    with client.stream("GET", f"/api/stream/{session_id}") as stream:
        for line in stream.iter_lines():
            if not line.startswith("data: "):
                continue
            event = json.loads(line[6:])
            if event["type"] == "payload":
                payload = event
            elif event["type"] == "tool_call":
                print(f"  [{event['agent']}] -> {event['tool']}({event['args']})")
            elif event["type"] == "tool_result":
                result = str(event["result"])[:160]
                print(f"  [{event['agent']}] <- {event['tool']} "
                      f"({event['duration_ms']}ms) {result}")
            elif event["type"] in ("agent_start", "note"):
                print(f"  [{event['agent']}] {event['type']}"
                      f"{': ' + event['text'] if event.get('text') else ''}")
    print("\nstatus:", payload["status"], "| verdict:", payload["verdict"])
    print("extracted:", json.dumps(payload["extracted"], indent=1)[:800])
    for flag in payload["flags"]:
        print(f"  FLAG {flag['id']} {flag['rule']} {flag['name']} "
              f"[{flag['severity']}] - {flag['quote'][:110]}")
    print("unchecked:", payload["unchecked"])
    drafts = payload.get("drafts") or {}
    for key in ("verification_request", "regulator_report"):
        draft = drafts.get(key) or {}
        print(f"draft {key}: subject={draft.get('subject')!r} "
              f"body_chars={len(draft.get('body') or '')}")
    return 0 if payload["status"] == "ok" else 1


if __name__ == "__main__":
    sys.exit(main_run())
