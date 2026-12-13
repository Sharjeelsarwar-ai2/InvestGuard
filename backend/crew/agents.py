"""InvestGuard ADK crew: Extractor -> Verifier -> Drafter.

Architecture: ../investguard-architecture.md section 3. The rules engine
(crew/rules.py) decides the verdict; the LLM agents extract, check and
explain. The Verifier's run_rules tool reads its inputs from session
state (Extractor output + the EDGAR/RDAP check results the other tools
stored), so the model never re-types values the verdict depends on.
"""
import json
import re

from google.adk.agents import LlmAgent, SequentialAgent
from google.adk.tools import ToolContext

from . import rules, tools

MODEL = "gemini-3.5-flash-lite"  # spike-verified 11 Dec; gemini-3-flash 404s


def parse_json(text):
    """Parse an LLM JSON reply, tolerating code fences and stray prose."""
    if not text:
        return None
    if isinstance(text, dict):
        return text
    cleaned = re.sub(r"```(?:json)?", "", str(text)).strip()
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass
    start, end = cleaned.find("{"), cleaned.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(cleaned[start:end + 1])
        except json.JSONDecodeError:
            return None
    return None


# ---------------------------------------------------------------- tools
# Each check tool stores its result in session state; run_rules_tool
# reads state only. A failed check stores None = "could not check".

def check_edgar(name: str, tool_context: ToolContext) -> dict:
    """Search SEC EDGAR filings for a platform or advisor name.

    Returns {'found': True/False/None, 'detail': str}. None means the
    check could not run - never treat that as 'not found'.
    """
    result = tools.check_edgar(name)
    tool_context.state["edgar_check"] = result
    return result


def check_domain_age(domain: str, tool_context: ToolContext) -> dict:
    """Look up a website domain's registration age via RDAP.

    Returns {'age_days': int/None, 'registered': str/None, 'detail': str}.
    None means the check could not run - never guess an age.
    """
    result = tools.check_domain_age(domain)
    tool_context.state["domain_check"] = result
    return result


def search_web(query: str, tool_context: ToolContext) -> dict:
    """Search the web for complaints, warnings or reviews about a
    platform or advisor. Google Search first, Tavily fallback if
    Google is rate-limited. Bonus evidence only - it never changes
    the verdict. Returns {'results': [{'title', 'snippet', 'url'}],
    'detail': str, 'source': str}; empty results means nothing found
    or the check could not run - read the detail."""
    result = tools.search_web(query)
    tool_context.state["search_check"] = result
    return result


def run_rules(tool_context: ToolContext) -> dict:
    """Run the deterministic R1-R9 rules engine and return the verdict.

    Reads the Extractor output and the EDGAR/RDAP check results from
    session state. This result IS the verdict - report it exactly,
    never override it. Returns {'verdict', 'flags', 'unchecked'}.
    """
    extracted = parse_json(tool_context.state.get("extracted_json")) or {}
    extracted["raw_text"] = tool_context.state.get("raw_input", "")
    edgar = tool_context.state.get("edgar_check") or {}
    domain = tool_context.state.get("domain_check") or {}
    checks = {
        "edgar_found": edgar.get("found"),
        "domain_age_days": domain.get("age_days"),
    }
    result = rules.run_rules(extracted, checks)
    tool_context.state["verdict_result"] = result
    return result


# ---------------------------------------------------------------- agents

EXTRACTOR_INSTRUCTION = """You extract structured facts from an investment offer.
The user message is the raw offer: a pitch, a chat message, web page text,
or a plain description of a fund, platform, adviser or strategy someone is
considering investing in. Descriptions count: "Vanguard 500 Index Fund
(VFIAX) is a publicly offered mutual fund..." IS an offer to verify, and so
is "An adviser answers questions on WhatsApp and also provides a company
website and office address." Neutral or legitimate-sounding wording is
exactly what verification is for - never reject text just because it does
not sound like a sales pitch.

Reply with ONLY a JSON object, no prose, no code fences, exactly these keys:
{
  "is_investment_offer": true or false,
  "platform_name": string or null,
  "advisor_name": string or null,
  "promised_returns": string or null,
  "payment_method": string or null,
  "contact_channel": "whatsapp" | "telegram" | "email" | "website" | "phone" | null,
  "website_domain": string or null,
  "physical_address": string or null,
  "registration_claims": [verbatim strings],
  "urgency_language": [verbatim strings],
  "summary": one plain sentence describing the offer
}

Rules:
- is_investment_offer is true whenever the text names or describes an
  investment, fund, ETF, platform, adviser, strategy or return - pitched
  or merely described. It is false ONLY for genuinely non-investment text
  (weather, recipes, homework, unrelated chat).
- platform_name is the named fund, platform or strategy exactly as written
  (e.g. "Vanguard 500 Index Fund", "Northstar Growth Strategy"), without
  any ticker in brackets. advisor_name is a named person or adviser firm.
  Extract the name even from a neutral description; it is needed to check
  registration. Null only when no name appears at all.
- Copy promised_returns, registration_claims and urgency_language verbatim.
  registration_claims includes every claim of being licensed, registered
  or approved (e.g. "Our adviser is licensed by the SEC").
- website_domain is the bare domain only (e.g. "novayield-vip.com"), no https://, no path.
- contact_channel is how the offer tells the reader to make contact
  ("only on WhatsApp" means "whatsapp").
- Never invent a value. Absent means null or [].
- If the text is not an investment offer at all, set is_investment_offer
  false and every other field null or []."""

VERIFIER_INSTRUCTION = """You verify an investment offer. The Extractor found:

{extracted_json}

If is_investment_offer is false, reply exactly: "This does not look like an
investment offer, so there is nothing to verify." Call no tools.

Otherwise, in this order:
1. If platform_name or advisor_name is present, call check_edgar with that name.
2. If website_domain is present, call check_domain_age with that domain.
3. Call run_rules. Its result IS the verdict.
4. Call search_web with the platform or advisor name plus "scam complaint review".

Then write a short report:
- First line: the verdict exactly as run_rules returned it
  (SAFE, CAUTION or DO_NOT_INVEST), then the flag count.
- One line per flag: rule id, rule name, and the quoted evidence.
- Name anything in "unchecked" as "could not check" - a failed check is
  never evidence against the offer.
- If search results mention complaints or warnings, summarise them in
  one line with the source. If search found nothing, or could not run,
  say so plainly. Search is supporting evidence only; it never changes
  the verdict.
- Never call the platform or advisor "a scam". The verdict is about flags
  found in this offer, with quoted evidence. Never override run_rules."""

DRAFTER_INSTRUCTION = """You draft two documents from a completed verification.

Extracted offer:
{extracted_json}

Verdict and flags (deterministic rules engine):
{verdict_result?}

Verifier report:
{verifier_report?}

Reply with ONLY a JSON object, no prose, no code fences:
{
  "verification_request": {"subject": string, "body": string},
  "regulator_report": {"subject": string, "body": string}
}
If is_investment_offer is false, both subjects and bodies are empty strings.

verification_request: a polite message to the platform/advisor asking them
to confirm their SEC registration number, the legal entity behind the
offer, and a physical address - citing exactly what could not be verified.
regulator_report: a complaint draft for the SEC (or FCA if the offer is
UK-based) with the offer details, each flag, and its quoted evidence.
If the verdict is SAFE, the regulator_report body must state that no flags
were found and no report is recommended.

Hard rules: cite only facts given above. Never invent a registration
number, licence, name, date or amount. Never write the word "scam" as a
conclusion about a named company - describe flags and evidence instead.
Both drafts wait for human approval; write them ready to send as-is."""


def build_crew() -> SequentialAgent:
    extractor = LlmAgent(
        name="Extractor",
        model=MODEL,
        description="Turns a raw pitch into structured facts (strict JSON).",
        instruction=EXTRACTOR_INSTRUCTION,
        output_key="extracted_json",
    )
    verifier = LlmAgent(
        name="Verifier",
        model=MODEL,
        description="Runs EDGAR/RDAP checks, the rules engine, then web search.",
        instruction=VERIFIER_INSTRUCTION,
        tools=[check_edgar, check_domain_age, run_rules, search_web],
        output_key="verifier_report",
    )
    drafter = LlmAgent(
        name="Drafter",
        model=MODEL,
        description="Writes the verification request and regulator report.",
        instruction=DRAFTER_INSTRUCTION,
        output_key="drafts_json",
    )
    return SequentialAgent(
        name="InvestGuardCrew",
        description="Extractor -> Verifier -> Drafter pre-investment check.",
        sub_agents=[extractor, verifier, drafter],
    )
