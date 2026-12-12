"""InvestGuard deterministic rules engine (R1-R7).

Built 12 Dec 2026 from investguard-architecture.md (FINAL) so Saturday's
build is not blocked on the rules table. Pure Python, no app imports:
drop into backend/crew/ untouched, or replace with Hasnain's rules.py
if his version arrives - the interface is run_rules(extracted, checks).

The rules decide the verdict; the LLM only explains. Thin evidence
defaults to CAUTION, never SAFE. A check that could not run produces
no flag and is reported in `unchecked`, never guessed.
"""
import re

HIGH = "high"
MEDIUM = "medium"

RULE_NAMES = {
    "R1": "Guaranteed / fixed high returns",
    "R2": "No verifiable registration",
    "R3": "Newborn domain",
    "R4": "Fake paperwork",
    "R5": "Crypto-address payment",
    "R6": "Disappearing contact",
    "R7": "Urgency + secrecy pressure",
}
HIGH_RULES = {"R1", "R4", "R5"}
DOMAIN_MIN_AGE_DAYS = 90

_PATTERNS = {
    "R1": [
        r"guarantee[ds]?\b[^.]{0,60}\b(return|profit|income|%\b)",
        r"risk[-\s]?free",
        r"\b\d+(\.\d+)?\s*%\s*(daily|per day|a day|weekly|per week|monthly)\b",
        r"fixed\s+(daily|weekly|monthly)?\s*(return|profit|income)",
        r"double your (money|investment)",
    ],
    "R4": [
        r"registration certificate",
        r"certificate of registration",
        r"form d\b[^.]{0,60}\b(approved|approval|proof|registered|licensed)\b",
        r"\b(sec|fca)[-\s]?(approved|certified|endorsed)\b",
    ],
    "R5": [
        r"\b(btc|bitcoin|eth|ethereum|usdt|tether|crypto)\b[^.]{0,60}\b(wallet|address)\b",
        r"\b(send|transfer|deposit|pay)\b[^.]{0,40}\b(wallet|0x[0-9a-f]{6,}|bc1[0-9a-z]{6,})\b",
        r"\b0x[0-9a-fA-F]{40}\b",
        r"\bbc1[0-9a-z]{20,}\b",
    ],
    "R7": [
        r"\b(deposit|invest|act|join|sign up)\s+(now|today|immediately)\b",
        r"limited (slots|spots|seats|time|offer)",
        r"don'?t tell (anyone|anybody)",
        r"keep (this|it) (secret|between us|confidential)",
        r"(offer|bonus|slot)s?\s+(expires|ends|closing)\s+(soon|today|tonight)",
        r"only \d+ (slots|spots|seats) (left|remaining)",
    ],
}


def _quote(text, match):
    """Return the sentence containing the match, trimmed for display."""
    start = max(text.rfind(".", 0, match.start()), text.rfind("\n", 0, match.start())) + 1
    ends = [i for i in (text.find(".", match.end()), text.find("\n", match.end())) if i != -1]
    end = min(ends) + 1 if ends else len(text)
    return text[start:end].strip()[:240]


def _flag(rule, quote, source):
    return {
        "rule": rule,
        "name": RULE_NAMES[rule],
        "quote": quote,
        "source": source,
        "severity": HIGH if rule in HIGH_RULES else MEDIUM,
    }


def run_rules(extracted, checks=None):
    """extracted: Extractor JSON (see architecture section 3) plus
    'raw_text'. checks: {'edgar_found': True/False/None,
    'domain_age_days': int/None} - None means could not check.
    Returns {'verdict', 'flags', 'unchecked'}."""
    checks = checks or {}
    text = extracted.get("raw_text") or ""
    flags, unchecked = [], []

    for rule in ("R1", "R4", "R5", "R7"):
        for pat in _PATTERNS[rule]:
            m = re.search(pat, text, re.IGNORECASE)
            if m:
                flags.append(_flag(rule, _quote(text, m), "the pitch itself"))
                break

    edgar = checks.get("edgar_found")
    if edgar is False:
        name = extracted.get("platform_name") or extracted.get("advisor_name") or "this platform"
        flags.append(_flag("R2", f"No SEC EDGAR filing found for '{name}'", "SEC EDGAR search"))
    elif edgar is None:
        unchecked.append("SEC EDGAR registration (could not check)")

    age = checks.get("domain_age_days")
    if age is not None and age < DOMAIN_MIN_AGE_DAYS:
        flags.append(_flag("R3", f"Domain registered {age} days ago", "RDAP domain lookup"))
    elif age is None and extracted.get("website_domain"):
        unchecked.append("Domain age (could not check)")

    channel = (extracted.get("contact_channel") or "").lower()
    if channel in ("whatsapp", "telegram") and not extracted.get("website_domain") \
            and not extracted.get("physical_address"):
        flags.append(_flag("R6", f"Contact is {channel}-only, no company domain or address",
                           "the pitch itself"))

    flags.sort(key=lambda f: f["rule"])
    for i, f in enumerate(flags, 1):
        f["id"] = f"{i:02d}"

    if any(f["severity"] == HIGH for f in flags) or len(flags) >= 3:
        verdict = "DO_NOT_INVEST"
    elif flags or unchecked:
        verdict = "CAUTION"
    else:
        verdict = "SAFE"
    return {"verdict": verdict, "flags": flags, "unchecked": unchecked}
