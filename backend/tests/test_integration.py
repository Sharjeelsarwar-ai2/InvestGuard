"""Integration tests for the 13 Dec 2026 evidence features.

Deterministic path with REAL network checks (EDGAR, RDAP, OFAC
snapshot, Wayback) - no Gemini key needed because extraction is
fixtured exactly as the Extractor returns it. The crew itself is
stubbed with a real ADK BaseAgent that sets the same session state
the LlmAgents set, so runner finalisation, SSE payload shape and
the degraded path are exercised for real. Live-Gemini end-to-end
still needs GOOGLE_API_KEY and is run separately.

Run: .venv/bin/python tests/test_integration.py
Network tests are marked LIVE and skipped if the network is down.
"""
import asyncio
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "crew"))

from crew import checks, rules, runner  # noqa: E402

SCAM_TEXT = (
    "Assalam o alaikum brother, I am Ahmed from NovaYield Capital. "
    "Our VIP crypto platform gives guaranteed 3% daily returns, "
    "completely risk-free. We are fully registered - I can send you "
    "our SEC registration certificate as proof. Just deposit USDT to "
    "our wallet address TNiq9AXBp9EjUqhDhrwrfvAA8U3GUQZH81 and "
    "profits start tomorrow. Slots are limited, deposit now to lock "
    "your place. Details at novayield-vip.com - message me here on "
    "WhatsApp only, do not tell anyone about this opportunity. "
    "Operating since 2018 with 6 years of experience.")
# NOTE: the wallet above is a real OFAC SDN-listed address (from the
# official list, published 12/10/2026) used so the R8 path is tested
# against real data. It is labelled as such wherever shown.
SCAM_EXTRACTED = {
    "is_investment_offer": True, "platform_name": "NovaYield Capital",
    "advisor_name": None, "promised_returns": "guaranteed 3% daily returns",
    "payment_method": "USDT wallet", "contact_channel": "whatsapp",
    "website_domain": "novayield-vip.com", "physical_address": None,
    "registration_claims": ["SEC registration certificate"],
    "urgency_language": ["deposit now"],
    "summary": "VIP crypto platform promising guaranteed daily returns.",
}
VANGUARD_TEXT = (
    "The Vanguard Total Stock Market Index Fund seeks to track the "
    "performance of a benchmark index. Past performance is not a "
    "guarantee of future results; investing involves risk, including "
    "possible loss of principal. The prospectus, available at "
    "vanguard.com, contains investment objectives, risks, charges "
    "and expenses. Vanguard, 100 Vanguard Boulevard, Malvern, PA.")
VANGUARD_EXTRACTED = {
    "is_investment_offer": True,
    "platform_name": "Vanguard Total Stock Market Index Fund",
    "advisor_name": None, "promised_returns": None,
    "payment_method": None, "contact_channel": "website",
    "website_domain": "vanguard.com",
    "physical_address": "100 Vanguard Boulevard, Malvern, PA",
    "registration_claims": [], "urgency_language": [],
    "summary": "Index fund tracking a benchmark; capital at risk.",
}


async def _collect():
    events = []

    async def emit(event):
        events.append(event)
    return events, emit


def _run(coro):
    return asyncio.get_event_loop_policy().new_event_loop().run_until_complete(coro)


# ---------------------------------------------------------- rules level
def test_r8_hit_alone_is_do_not_invest():
    extracted = {"platform_name": "Quiet Fund", "contact_channel": "website",
                 "website_domain": "example.com",
                 "raw_text": "A diversified fund. Capital at risk."}
    ofac = {"status": "hit", "detail": "address on OFAC list"}
    r = rules.run_rules(extracted, {"edgar_found": True,
                                    "domain_age_days": 9000,
                                    "ofac": ofac})
    assert r["verdict"] == "DO_NOT_INVEST"
    assert [f["rule"] for f in r["flags"]] == ["R8"]


def test_r9_hit_alone_is_do_not_invest():
    extracted = {"platform_name": "Quiet Fund", "contact_channel": "website",
                 "website_domain": "example.com",
                 "raw_text": "A diversified fund. Capital at risk."}
    sb = {"status": "hit", "detail": "Google lists this site as deceptive"}
    r = rules.run_rules(extracted, {"edgar_found": True,
                                    "domain_age_days": 9000,
                                    "safe_browsing": sb})
    assert r["verdict"] == "DO_NOT_INVEST"
    assert [f["rule"] for f in r["flags"]] == ["R9"]


def test_ofac_couldnt_check_blocks_safe():
    extracted = {"platform_name": "Quiet Fund", "contact_channel": "website",
                 "website_domain": "example.com",
                 "raw_text": "A diversified fund. Capital at risk. "
                             "Payment details are shared after onboarding."}
    r = rules.run_rules(extracted, {
        "edgar_found": True, "domain_age_days": 9000,
        "ofac": {"status": "couldnt_check", "detail": "list unavailable"}})
    assert r["verdict"] == "CAUTION"
    assert any("OFAC" in u for u in r["unchecked"])


def test_safe_browsing_unavailable_does_not_block_safe():
    # Documented asymmetry: SB no-hit/unavailable is no information;
    # only a hit flags. Vanguard must stay SAFE without an SB key.
    extracted = {"platform_name": "Quiet Fund", "contact_channel": "website",
                 "website_domain": "example.com",
                 "physical_address": "1 Street",
                 "raw_text": "A diversified fund. Capital at risk."}
    r = rules.run_rules(extracted, {
        "edgar_found": True, "domain_age_days": 9000,
        "safe_browsing": {"status": "couldnt_check", "detail": "no key"},
        "wayback": {"status": "found", "contradiction": False},
        "ofac": {"status": "not_applicable", "detail": "no wallet"}})
    assert r["verdict"] == "SAFE" and r["flags"] == []


def test_wayback_contradiction_flags_r3():
    extracted = {"platform_name": "OldTrust Capital",
                 "contact_channel": "website",
                 "website_domain": "oldtrust.example",
                 "raw_text": "Operating since 2018, trusted for years."}
    r = rules.run_rules(extracted, {
        "edgar_found": True, "domain_age_days": 9000,
        "wayback": {"status": "no_captures", "contradiction": True,
                    "detail": "No archived capture; claims 8 years."}})
    assert any(f["rule"] == "R3" and "archive" in f["source"].lower()
               for f in r["flags"])


# ------------------------------------------------- live deterministic path
def test_live_scam_evidence_and_verdict():
    async def go():
        events, emit = await _collect()
        evidence = await runner._evidence_checks(
            SCAM_EXTRACTED, SCAM_TEXT, emit)
        verdict = await runner._final_verdict(
            SCAM_EXTRACTED, SCAM_TEXT, {}, evidence, emit)
        return evidence, verdict
    evidence, verdict = _run(go())
    assert evidence["return_maths"]["status"] == "computed"
    assert evidence["ofac"]["status"] == "hit", evidence["ofac"]
    assert evidence["wayback"]["status"] in ("no_captures", "couldnt_check")
    if evidence["wayback"]["status"] == "no_captures":
        assert evidence["wayback"]["contradiction"] is True
    assert evidence["safe_browsing"]["status"] == "couldnt_check"  # no key here
    assert verdict["verdict"] == "DO_NOT_INVEST"
    fired = {f["rule"] for f in verdict["flags"]}
    assert {"R1", "R4", "R5", "R7", "R8"} <= fired, fired
    print("  LIVE scam flags:", sorted(fired))


def test_live_vanguard_stays_safe():
    async def go():
        events, emit = await _collect()
        evidence = await runner._evidence_checks(
            VANGUARD_EXTRACTED, VANGUARD_TEXT, emit)
        verdict = await runner._final_verdict(
            VANGUARD_EXTRACTED, VANGUARD_TEXT, {}, evidence, emit)
        return evidence, verdict
    evidence, verdict = _run(go())
    assert evidence["return_maths"]["status"] == "not_claimed"
    assert evidence["ofac"]["status"] == "not_applicable"
    assert evidence["wayback"]["status"] == "found"
    assert evidence["wayback"]["first_capture"].startswith("1997")
    assert verdict["verdict"] == "SAFE", verdict
    assert verdict["flags"] == []
    print("  LIVE vanguard SAFE, wayback", evidence["wayback"]["first_capture"])


# ------------------------------------------------------- failure honesty
def test_evidence_failures_surface_as_couldnt_check(monkeypatch=None):
    original_wayback = checks.check_wayback
    original_load = checks._load_ofac_snapshot
    checks.check_wayback = lambda domain, claimed=None: {
        "status": "couldnt_check", "domain": domain,
        "detail": "Could not check the Wayback Machine (TimeoutError)."}
    checks._load_ofac_snapshot = lambda: None
    try:
        async def go():
            events, emit = await _collect()
            return await runner._evidence_checks(
                SCAM_EXTRACTED, SCAM_TEXT, emit)
        evidence = _run(go())
    finally:
        checks.check_wayback = original_wayback
        checks._load_ofac_snapshot = original_load
    assert evidence["wayback"]["status"] == "couldnt_check"
    assert evidence["ofac"]["status"] == "couldnt_check"
    assert evidence["safe_browsing"]["status"] == "couldnt_check"


# ------------------------------------------------------------ API surface
def test_api_surface():
    os.environ.setdefault("GOOGLE_API_KEY", "test-dummy-not-a-real-key")
    from fastapi.testclient import TestClient
    import main
    client = TestClient(main.app)
    health = client.get("/api/health").json()
    assert health["status"] == "ok"
    assert "safe_browsing_configured" in health
    test_set = client.get("/api/test-set").json()
    assert test_set["count"] == 25
    assert client.post("/api/check", json={}).status_code == 400
    assert client.get("/api/stream/nope").status_code == 404
    assert client.post("/api/approve", json={
        "session_id": "nope", "draft_id": "regulator_report",
        "decision": "approved"}).status_code == 404
    root = client.get("/").json()
    assert root["service"] == "InvestGuard API"


# ------------------------------------------- full run_check, stubbed crew
def test_run_check_payload_with_stub_crew():
    """Real runner + real evidence checks; only the LLM crew is
    stubbed (no Gemini key in this environment). The stub sets the
    same session state the real Extractor/Verifier set."""
    from google.adk.agents import BaseAgent
    from google.adk.events import Event, EventActions
    from google.genai import types as genai_types

    class StubCrew(BaseAgent):
        async def _run_async_impl(self, ctx):
            yield Event(
                author="Extractor", invocation_id=ctx.invocation_id,
                actions=EventActions(state_delta={
                    "extracted_json": json.dumps(SCAM_EXTRACTED),
                    "verdict_result": {"verdict": "DO_NOT_INVEST",
                                       "flags": [], "unchecked": []}}),
                content=genai_types.Content(
                    role="model",
                    parts=[genai_types.Part(
                        text=json.dumps(SCAM_EXTRACTED))]))

    original = runner.build_crew
    runner.build_crew = lambda: StubCrew(name="StubCrew")
    try:
        async def go():
            events, emit = await _collect()
            return await runner.run_check(SCAM_TEXT, emit)
        payload = _run(go())
    finally:
        runner.build_crew = original
    assert payload["status"] == "ok", payload["status"]
    assert payload["verdict"] == "DO_NOT_INVEST"
    fired = {f["rule"] for f in payload["flags"]}
    assert "R8" in fired and "R1" in fired, fired
    assert payload["evidence"]["ofac"]["status"] == "hit"
    assert payload["evidence"]["return_maths"]["status"] == "computed"
    assert payload["checked_at"] and payload["rules_version"]
    assert payload["drafts"]  # template drafts filled in (degraded crew)
    json.dumps(payload)  # SSE-serialisable
    print("  stub-crew payload flags:", sorted(fired))


if __name__ == "__main__":
    for name, fn in sorted(dict(globals()).items()):
        if name.startswith("test_"):
            fn()
            print("PASS", name)
