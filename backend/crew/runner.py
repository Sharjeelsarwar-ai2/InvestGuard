"""Run the InvestGuard crew once and stream trace events.

run_check(raw_input, emit) drives the SequentialAgent, translates ADK
events into plain trace dicts for the UI (agent started, tool called,
tool result, agent text), and returns the final verdict payload.

Reliability backbone: the verdict comes from the Verifier's run_rules
tool result in session state. If that tool never fired (model skipped
it, rate limit, timeout), the backend recomputes the verdict itself
from the Extractor output + its own EDGAR/RDAP calls, and says so in
the trace. Same for drafts: if the Drafter never ran, template drafts
citing the flags fill in. The card never shows a verdict the rules
engine did not produce, and a Gemini quota failure never leaves the
user with an empty result once extraction succeeded.
"""
import asyncio
import time
from datetime import datetime, timezone

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from . import checks, gate, rules, tools
from .agents import build_crew, parse_json

APP_NAME = "investguard"
TIMEOUT_SECONDS = 60
RULES_VERSION = "R1-R9 (13 Dec 2026)"


def _is_rate_limit(exc):
    text = f"{type(exc).__name__} {exc}".lower()
    return "429" in text or "resource_exhausted" in text or "rate" in text


async def _evidence_checks(extracted, raw_input, send):
    """Deterministic evidence checks run by the backend itself (no
    Gemini quota, cannot be skipped by the model): return maths,
    OFAC wallet screening, Wayback first capture, Safe Browsing.
    Each emits trace events like the Verifier's tools."""
    evidence = {
        "return_maths": checks.return_maths(
            raw_input, extracted.get("promised_returns")),
    }
    addresses = checks.extract_addresses(raw_input)
    await send({"type": "tool_call", "agent": "Backend",
                "tool": "screen_ofac",
                "args": {"addresses": [a["address"] for a in addresses]}})
    started = time.time()
    evidence["ofac"] = await asyncio.to_thread(
        checks.screen_addresses, addresses)
    await send({"type": "tool_result", "agent": "Backend",
                "tool": "screen_ofac", "result": evidence["ofac"],
                "duration_ms": round((time.time() - started) * 1000)})

    domain = extracted.get("website_domain")
    claimed_years = checks.extract_claimed_years(raw_input)
    await send({"type": "tool_call", "agent": "Backend",
                "tool": "check_wayback",
                "args": {"domain": domain,
                         "claimed_years": claimed_years}})
    started = time.time()
    evidence["wayback"] = await asyncio.to_thread(
        checks.check_wayback, domain, claimed_years)
    await send({"type": "tool_result", "agent": "Backend",
                "tool": "check_wayback", "result": evidence["wayback"],
                "duration_ms": round((time.time() - started) * 1000)})

    urls = checks.extract_urls(raw_input, domain)
    await send({"type": "tool_call", "agent": "Backend",
                "tool": "check_safe_browsing", "args": {"urls": urls}})
    started = time.time()
    evidence["safe_browsing"] = await asyncio.to_thread(
        checks.check_safe_browsing, urls)
    await send({"type": "tool_result", "agent": "Backend",
                "tool": "check_safe_browsing",
                "result": evidence["safe_browsing"],
                "duration_ms": round((time.time() - started) * 1000)})
    return evidence


async def _final_verdict(extracted, raw_input, state, evidence, send):
    """The verdict always comes from a backend recompute of the rules
    engine over every check result. EDGAR and RDAP are deterministic
    backend checks here (eval fix, 13 Dec): the 25-case eval showed
    the Verifier never called check_edgar when the Extractor left
    names null, so every verdict carried EDGAR could-not-check. The
    backend now runs both itself whenever a name/domain is present -
    the model cannot skip them - reusing the Verifier's stored
    result only when it already ran the same check. Free of Gemini
    quota and deterministic even if the model batched tool calls in
    an unexpected order."""
    name = extracted.get("platform_name") or extracted.get("advisor_name")
    domain = extracted.get("website_domain")
    edgar = state.get("edgar_check")
    if extracted.get("registration_identity_unknown") or not name:
        # No legal entity was provided (borderline-02), or no claimed
        # entity name survived the gate (scam-07: name came only from
        # the domain): an EDGAR search on a strategy/product/domain
        # name proves nothing either way, so registration stays
        # could-not-check - including any Verifier-stored result.
        edgar = None
        name = None
    if edgar is None and name:
        await send({"type": "tool_call", "agent": "Backend",
                    "tool": "check_edgar", "args": {"name": name}})
        started = time.time()
        edgar = await asyncio.to_thread(tools.check_edgar, name)
        await send({"type": "tool_result", "agent": "Backend",
                    "tool": "check_edgar", "result": edgar,
                    "duration_ms": round((time.time() - started) * 1000)})
    domain_check = state.get("domain_check")
    if domain_check is None and domain:
        await send({"type": "tool_call", "agent": "Backend",
                    "tool": "check_domain_age",
                    "args": {"domain": domain}})
        started = time.time()
        domain_check = await asyncio.to_thread(
            tools.check_domain_age, domain)
        await send({"type": "tool_result", "agent": "Backend",
                    "tool": "check_domain_age", "result": domain_check,
                    "duration_ms": round((time.time() - started) * 1000)})
    return rules.run_rules(
        {**extracted, "raw_text": raw_input},
        {"edgar_found": (edgar or {}).get("found"),
         "domain_age_days": (domain_check or {}).get("age_days"),
         "ofac": evidence.get("ofac"),
         "safe_browsing": evidence.get("safe_browsing"),
         "wayback": evidence.get("wayback")})


def _template_drafts(extracted, verdict_result):
    """Deterministic drafts when the Drafter agent never ran.
    Cites only the flags the rules engine produced."""
    name = (extracted.get("platform_name") or extracted.get("advisor_name")
            or "the platform")
    flags = verdict_result.get("flags", [])
    flag_lines = "\n".join(
        f"- {f['rule']} {f['name']}: \"{f['quote']}\" (source: {f['source']})"
        for f in flags) or "- No flags were found."
    unchecked = verdict_result.get("unchecked", [])
    unchecked_line = (" The following could not be checked: "
                      + "; ".join(unchecked) + ".") if unchecked else ""
    verification = {
        "subject": f"Please confirm your registration - {name}",
        "body": (
            f"Hello {name} team,\n\n"
            "Before considering this offer, please confirm:\n"
            "1. Your SEC registration number and the legal entity behind "
            "the offer.\n"
            "2. A physical business address.\n"
            "3. How client funds are held, and with which regulated "
            "institution.\n\n"
            f"Our check raised the following flags:\n{flag_lines}\n"
            f"{unchecked_line}\n\n"
            "Thank you."),
    }
    if verdict_result.get("verdict") == "SAFE":
        regulator_body = ("No flags were found in this offer, so no "
                          "regulator report is recommended.")
    else:
        regulator_body = (
            "I am reporting an investment offer that raised the following "
            f"flags in a pre-investment check (verdict: "
            f"{verdict_result.get('verdict')}):\n\n{flag_lines}\n"
            f"{unchecked_line}\n\n"
            f"Offer summary: {extracted.get('summary') or 'not available'}\n"
            "I have not sent any money. Please review whether this offer "
            "is registered and authorised.")
    regulator = {
        "subject": f"Report: unverified investment offer - {name}",
        "body": regulator_body,
    }
    return {"verification_request": verification,
            "regulator_report": regulator}


async def run_check(raw_input, emit):
    """emit: async callable taking one trace dict. Returns payload dict:
    {status, extracted, verdict, flags, unchecked, verifier_report,
     drafts, trace}. status: ok | not_an_offer | rate_limited |
     timeout | error."""
    trace = []

    async def send(event):
        event = {"t": round(time.time(), 3), **event}
        trace.append(event)
        await emit(event)

    session_service = InMemorySessionService()
    runner = Runner(agent=build_crew(), app_name=APP_NAME,
                    session_service=session_service)
    session = await session_service.create_session(
        app_name=APP_NAME, user_id="web", state={"raw_input": raw_input})
    message = types.Content(role="user", parts=[types.Part(text=raw_input)])

    seen_agents, tool_started = set(), {}
    status, error = "ok", None

    async def drive():
        async for event in runner.run_async(
                user_id="web", session_id=session.id, new_message=message):
            author = event.author or "Crew"
            if author not in seen_agents and author != "user":
                seen_agents.add(author)
                await send({"type": "agent_start", "agent": author})
            if not event.content or not event.content.parts:
                continue
            for part in event.content.parts:
                if getattr(part, "function_call", None):
                    fc = part.function_call
                    tool_started[fc.name] = time.time()
                    await send({"type": "tool_call", "agent": author,
                                "tool": fc.name, "args": dict(fc.args or {})})
                elif getattr(part, "function_response", None):
                    fr = part.function_response
                    started = tool_started.pop(fr.name, None)
                    await send({
                        "type": "tool_result", "agent": author,
                        "tool": fr.name,
                        "result": fr.response,
                        "duration_ms": (round((time.time() - started) * 1000)
                                        if started else None),
                    })
                elif getattr(part, "text", None) and part.text.strip():
                    if event.is_final_response():
                        await send({"type": "agent_text", "agent": author,
                                    "text": part.text.strip()})

    try:
        await asyncio.wait_for(drive(), timeout=TIMEOUT_SECONDS)
    except asyncio.TimeoutError:
        status = "timeout"
        await send({"type": "note", "agent": "Backend",
                    "text": f"Check timed out after {TIMEOUT_SECONDS}s; "
                            "showing the partial trace."})
    except Exception as exc:  # rate limit, model error, network
        status = "rate_limited" if _is_rate_limit(exc) else "error"
        error = f"{type(exc).__name__}: {exc}"[:300]
        await send({"type": "note", "agent": "Backend", "text": error})

    final = await session_service.get_session(
        app_name=APP_NAME, user_id="web", session_id=session.id)
    state = final.state if final else {}
    extracted = parse_json(state.get("extracted_json")) or {}
    # Deterministic gate (eval fix): descriptive legitimate inputs
    # must reach a verdict, and names must exist for EDGAR to run.
    extracted, gate_notes = gate.apply_gate(extracted, raw_input)
    for note in gate_notes:
        await send({"type": "note", "agent": "Backend", "text": note})
    verdict_result = state.get("verdict_result")
    drafts = parse_json(state.get("drafts_json"))

    evidence = {}
    if extracted.get("is_investment_offer") is False:
        status = "not_an_offer"
    elif extracted:
        # Evidence checks + final verdict are deterministic backend
        # work; they run whether or not the crew survived Gemini
        # quota. If the Verifier's run_rules disagreed (it cannot see
        # the evidence checks), the recompute wins and says so.
        evidence = await _evidence_checks(extracted, raw_input, send)
        recomputed = await _final_verdict(
            extracted, raw_input, state, evidence, send)
        if verdict_result and (
                recomputed["verdict"] != verdict_result.get("verdict")
                or [f["rule"] for f in recomputed["flags"]]
                != [f["rule"] for f in verdict_result.get("flags", [])]):
            await send({"type": "note", "agent": "Backend",
                        "text": "Final verdict includes the backend "
                                "evidence checks (OFAC, Wayback, Safe "
                                "Browsing) the Verifier cannot see; "
                                "backend recompute wins."})
        elif not verdict_result:
            await send({"type": "note", "agent": "Backend",
                        "text": "Verifier did not call the rules engine; "
                                "backend ran the checks and rules "
                                "directly."})
        verdict_result = recomputed
    if verdict_result and not drafts:
        drafts = _template_drafts(extracted, verdict_result)
        await send({"type": "note", "agent": "Backend",
                    "text": "Drafter did not run; template drafts citing "
                            "the flags were prepared instead."})
    degraded = status != "ok" and bool(verdict_result)
    if degraded:
        status = "ok"  # verdict + drafts present; trace explains the gap

    payload = {
        "status": status,
        "degraded": degraded,
        "error": error,
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "rules_version": RULES_VERSION,
        "evidence": evidence,
        "extracted": extracted or None,
        "verdict": (verdict_result or {}).get("verdict"),
        "flags": (verdict_result or {}).get("flags", []),
        "unchecked": (verdict_result or {}).get("unchecked", []),
        "verifier_report": state.get("verifier_report"),
        "drafts": drafts,
        "trace": trace,
    }
    await send({"type": "result", "agent": "Backend",
                "status": status, "verdict": payload["verdict"]})
    payload["trace"] = trace
    return payload
